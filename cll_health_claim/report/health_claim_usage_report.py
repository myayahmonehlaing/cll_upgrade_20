from odoo import fields, models, tools
from psycopg2 import sql
from types import SimpleNamespace


class HealthClaimUsageReport(models.Model):
    _name = "health.claim.usage.report"
    _description = "Health Claim Usage Report"
    _auto = False
    _order = "employee_id, medical_type_id, line_type, allocation_id"

    employee_id = fields.Many2one("hr.employee", string="Employee", readonly=True)
    fingerprint_id = fields.Char(string="Fingerprint ID", readonly=True)
    medical_type_id = fields.Many2one(
        "health.claim.medical.type", string="Medical Type", readonly=True
    )
    allocation_id = fields.Many2one(
        "health.claim.allocation", string="Allocation", readonly=True
    )
    line_type = fields.Selection(
        [("allocation", "Allocation"), ("usage", "Claimed")],
        string="Type",
        readonly=True,
    )
    claim_line_id = fields.Many2one(
        "health.claim.line", string="Claim Line", readonly=True
    )
    expense_date = fields.Date("Expense Date", readonly=True)
    allocation_date_from = fields.Date("Allocation From", readonly=True)
    allocation_date_to = fields.Date("Allocation To", readonly=True)
    allocation_state = fields.Selection(
        [("confirm", "To Approve"), ("refuse", "Refused"), ("validate", "Approved")],
        string="Allocation State",
        readonly=True,
    )
    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    department_id = fields.Many2one("hr.department", string="Department", readonly=True)
    allocation_type = fields.Selection(
        [
            ("employee", "By Employee"),
            ("company", "By Company"),
            ("department", "By Department"),
        ],
        string="Allocation Type",
        readonly=True,
    )

    original_currency_id = fields.Many2one(
        "res.currency", string="Original Currency", readonly=True
    )
    original_amount = fields.Monetary(
        "Original Amount", currency_field="original_currency_id", readonly=True
    )
    currency_id = fields.Many2one("res.currency", string="Currency", readonly=True)

    amount = fields.Monetary("Amount", currency_field="currency_id", readonly=True)

    def init(self):
        """Create the SQL view when the module is installed/upgraded."""

        default_filters = SimpleNamespace(
            company_id=self.env["res.company"].search([]),
        )
        self.init_results(default_filters)


    def _get_employee_ids(self, company):
        """Return employee IDs based on health claim access groups."""
        user = self.env.user
        Employee = self.env["hr.employee"].sudo()

        company_ids = (company & self.env.companies).ids

        if not company_ids:
            return [0]

        company_domain = [
            ("company_id", "in", company_ids),
        ]

        # HR, Admin and Finance access
        if any(
            user.has_group(group)
            for group in (
                "cll_health_claim.group_health_claim_hr",
                "cll_health_claim.group_health_claim_admin",
                "cll_health_claim.group_health_claim_finance",
            )
        ):
            return Employee.search(company_domain).ids or [0]

        # Manager access
        if user.has_group(
            "cll_health_claim.group_health_claim_manager"
        ):
            employee_domain = company_domain + [
                "|",
                ("parent_id.user_id", "=", user.id),
                ("user_id", "=", user.id),
            ]
            return Employee.search(employee_domain).ids or [0]

        # Employee access
        if user.has_group(
            "cll_health_claim.group_health_claim_user"
        ):
            employee_domain = company_domain + [
                ("user_id", "=", user.id),
            ]
            return Employee.search(employee_domain).ids or [0]

        # No authorized health claim group
        return [0]

    def init_results(self, filters):
        employee_ids = self._get_employee_ids(filters.company_id)
        # --- 3️⃣ Create SQL parts dynamically ---
        query = sql.SQL("""
               CREATE VIEW health_claim_usage_report AS (
               -- Allocation Part (Positive amounts)
               SELECT row_number() OVER() AS id,report.* FROM (
               SELECT
                   alloc.id AS allocation_id,
                   emp.id AS employee_id,
                   emp.x_studio_fingerprint_id AS fingerprint_id,
                   alloc.medical_type_id AS medical_type_id,
                   alloc.amount AS original_amount,
                   alloc.currency_id AS original_currency_id,
                   CASE
                       WHEN alloc.currency_id != comp.currency_id THEN
                           alloc.amount / (
                               SELECT rate FROM res_currency_rate
                               WHERE currency_id = alloc.currency_id
                               AND name <= COALESCE(alloc.date_to, CURRENT_DATE)
                               ORDER BY name DESC LIMIT 1
                           )
                       ELSE alloc.amount
                   END AS amount,
                   comp.currency_id AS currency_id,
                   'allocation' AS line_type,
                   NULL::integer AS claim_line_id,
                   NULL::date AS expense_date,
                   alloc.date_from AS allocation_date_from,
                   alloc.date_to AS allocation_date_to,
                   alloc.state AS allocation_state,
                   alloc.company_id AS company_id,
                   alloc.department_id AS department_id,
                   alloc.conditional_type AS allocation_type
               FROM health_claim_allocation alloc
               JOIN health_claim_medical_type medtype ON alloc.medical_type_id = medtype.id
               JOIN res_company comp ON medtype.company_id = comp.id
               LEFT JOIN hr_employee emp ON emp.id = alloc.employee_id
               WHERE emp.id IN ({employee_ids})
               AND alloc.state = 'validate'

               UNION ALL

               -- Usage Part (Negative amounts)
               SELECT
                   NULL::integer AS allocation_id,
                   usage.employee_id AS employee_id,
                   usage.fingerprint_id AS fingerprint_id,
                   usage.medical_type_id AS medical_type_id,
                   -usage.total_used_amount AS original_amount,
                   usage.currency_id AS original_currency_id,
                   CASE
                       WHEN usage.currency_id != comp.currency_id THEN
                           -usage.total_used_amount / (
                               SELECT rate FROM res_currency_rate
                               WHERE currency_id = usage.currency_id
                               AND name <= COALESCE(usage.expense_date, CURRENT_DATE)
                               ORDER BY name DESC LIMIT 1
                           )
                       ELSE -usage.total_used_amount
                   END AS amount,
                   comp.currency_id AS currency_id,
                   'usage' AS line_type,
                   NULL::integer AS claim_line_id,
                   usage.expense_date AS expense_date,
                   NULL::date AS allocation_date_from,
                   NULL::date AS allocation_date_to,
                   NULL::varchar AS allocation_state,
                   usage.company_id AS company_id,
                   usage.department_id AS department_id,
                   NULL::varchar AS allocation_type
               FROM (
                   SELECT
                       emp.id AS employee_id,
                       emp.x_studio_fingerprint_id AS fingerprint_id,
                       medtype.company_id,
                       emp_pub.department_id,
                       cline.medical_type_id,
                       cline.expense_date,
                       cline.currency_id,
                       SUM(cline.amount) AS total_used_amount
                   FROM health_claim_line cline
                   JOIN health_claim claim ON cline.claim_id = claim.id
                   JOIN hr_employee emp ON claim.employee_id = emp.id
                   JOIN hr_employee_public emp_pub ON emp_pub.employee_id = emp.id
                   JOIN health_claim_medical_type medtype ON cline.medical_type_id = medtype.id
                   WHERE
                       cline.claim_id IS NOT NULL
                       AND claim.state NOT IN ('draft', 'reject', 'cancel')
                   GROUP BY emp.id, medtype.company_id, emp_pub.department_id,
                            cline.medical_type_id, cline.expense_date, cline.currency_id, cline.id
               ) usage
               JOIN res_company comp ON usage.company_id = comp.id
               WHERE usage.employee_id IN ({employee_ids})) AS report
           ) 
           """).format(employee_ids=sql.SQL(',').join(map(sql.Literal, employee_ids)))

        tools.drop_view_if_exists(self.env.cr, self._table)
        res = self.env.cr.execute(query)
        return res
