from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HealthClaimAllocation(models.Model):
    _name = "health.claim.allocation"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Health Claim Allocation"
    _check_company_auto = True

    name = fields.Char(string="Description")
    medical_type_id = fields.Many2one(
        "health.claim.medical.type", string="Medical Type"
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.company.currency_id.id,
    )
    amount = fields.Monetary(currency_field="currency_id", string="Amount")

    conditional_type = fields.Selection(
        [
            ("employee", "By Employee"),
            ("company", "By Company"),
            ("department", "By Department"),
            # ("category", "By Employee Tag"),
        ],
        string="Mode",
        default="employee",
        help="Allow to create requests in batchs:\n- By Employee: for a specific employee"
        "\n- By Company: all employees of the specified company"
        "\n- By Department: all employees of the specified department",
        # "\n- By Employee Tag: all employees of the specific employee group category",
    )
    date_from = fields.Date(string="From Date")
    date_to = fields.Date(string="To Date")
    employee_ids = fields.Many2many("hr.employee", string="Employees")
    department_id = fields.Many2one("hr.department", string="Department")
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda self: self.env.company
    )
    state = fields.Selection(
        [("confirm", "To Approve"), ("refuse", "Refused"), ("validate", "Approved")],
        string="Status",
        readonly=True,
        tracking=True,
        copy=False,
        default="confirm",
        help="The status is set to 'To Submit', when an allocation request is created."
        "\nThe status is 'To Approve', when an allocation request is confirmed by user."
        "\nThe status is 'Refused', when an allocation request is refused by manager."
        "\nThe status is 'Approved', when an allocation request is approved by manager.",
    )

    active = fields.Boolean(
        default=True,
        help="Set to false to archive the allocation request. Archived allocations are not deleted, but"
        " are not available in the allocation requests views.",
    )

    active_employee = fields.Boolean(
        compute="_compute_active_employee",
        string="Active Employee",
        help="Indicates if the employee is active. If the employee is not active, the field is set to False.",
    )

    employee_id = fields.Many2one(
        "hr.employee", string="Employee", ondelete="restrict"
    )

    parent_id = fields.Many2one('health.claim.allocation', string='Parent')
    linked_request_ids = fields.One2many('health.claim.allocation', 'parent_id', string='Linked Requests')

    def _compute_active_employee(self):
        """Compute the active_employee field based on the employee's active status."""
        for allocation in self:
            allocation.active_employee = all(
                employee.active for employee in allocation.employee_ids
            )

    def _check_allocation_used(self):
        """Check if the allocation has been used in any health claim lines."""
        ClaimLine = self.env['health.claim.line']

        condition_domain = {
            'company': lambda a: [('company_id', '=', a.company_id.id)],
            'department': lambda a: [('claim_id.employee_id.department_id', '=', a.department_id.id)],
            'employee': lambda a: ['|', ('claim_id.employee_id', 'in', a.employee_ids.ids),
                                   ('claim_id.employee_id', '=', a.employee_id.id)],
        }

        for allocation in self:
            domain = [
                ('expense_date', '>=', allocation.date_from),
                ('expense_date', '<=', allocation.date_to),
                ('medical_type_id', '=', allocation.medical_type_id.id),
                ('claim_id.state', 'not in', ['draft', 'cancel'])
            ] + condition_domain.get(allocation.conditional_type, lambda a: [])(allocation)

            if ClaimLine.search(domain, limit=1):
                return True

        return False


    @api.onchange("conditional_type")
    def _onchange_conditional_type(self):
        """Onchange method to reset fields based on the conditional_type."""
        if self.conditional_type == "employee":
            self.department_id = False
            self.company_id = False
        elif self.conditional_type == "company":
            self.employee_ids = False
            self.employee_id = False
            self.department_id = False
        elif self.conditional_type == "department":
            self.employee_ids = False
            self.employee_id = False
            self.company_id = False

    def _compute_from_employee_ids(self):
        for allocation in self:
            if len(allocation.employee_ids) == 1 and (
                allocation.employee_ids and allocation.conditional_type == 'employee'
            ):
                allocation.employee_id = allocation.employee_ids[0]._origin
            else:
                allocation.employee_id = False

    def _prepare_allocation_values(self, employees):
        self.ensure_one()
        return [{
            'name': self.name,
            'conditional_type': 'employee',
            'medical_type_id': self.medical_type_id.id,
            'date_from': self.date_from,
            'date_to': self.date_to,
            'currency_id': self.currency_id.id,
            'amount': self.amount,
            'parent_id': self.id,
            'employee_id': employee.id,
            'employee_ids': [(6, 0, [employee.id])],
            'state': 'confirm',
        } for employee in employees if (not employee.resource_calendar_id) or employee.resource_calendar_id.hours_per_day]

    def _action_validate_create_childs(self):
        allocation_vals = []
        for allocation in self:
            # In the case we are in conditional_type `employee` and there is only one employee we can keep the same allocation
            # Otherwise we do need to create an allocation for all employees to have a behaviour that is in line
            # with the other conditional_type
            if allocation.linked_request_ids:
                continue
            if allocation.state == 'validate' and (allocation.conditional_type in ['department', 'company'] or
                (allocation.conditional_type == 'employee' and len(allocation.employee_ids) > 1)):
                if allocation.conditional_type == 'employee':
                    employees = allocation.employee_ids
                elif allocation.conditional_type == 'department':
                    employees = allocation.department_id.member_ids
                else:
                    employees = self.env['hr.employee'].search([('company_id', '=', allocation.company_id.id)])

                allocation_vals += allocation._prepare_allocation_values(employees)
        if allocation_vals:
            self.env['health.claim.allocation'].with_context(
                mail_notify_force_send=False,
                mail_activity_automation_skip=True
            ).create(allocation_vals)
        self.linked_request_ids.filtered(lambda c: c.state != 'validate').action_validate()

    def action_validate(self):
        """Action to validate the allocation."""
        for allocation in self:
            allocation.state = "validate"
            allocation._action_validate_create_childs()
        return True

    def action_confirm(self):
        """Action to confirm the allocation."""
        for allocation in self:
            is_used = allocation._check_allocation_used()
            if is_used:
                raise ValidationError("You cannot reset to draft allocation as it has been used in claimed requests.")
            allocation.state = "confirm"
        return True

    def action_refuse(self):
        """Action to refuse the allocation"""
        for allocation in self:
            is_used = allocation._check_allocation_used()
            if is_used:
                raise ValidationError("You cannot refuse allocation as it has been used in claimed requests.")
            allocation.state = "refuse"
            linked_requests = allocation.mapped('linked_request_ids')
            if linked_requests:
                linked_requests.action_refuse()
        return True

    def write(self, values):
        result = super().write(values)
        if values.get('conditional_type') or values.get('employee_ids') or (values.get('state') and values['state'] == 'validate'):
            self._compute_from_employee_ids()
        if not self.linked_request_ids:
            return result
        write_vals = {
            field: values.get(field)
            for field in [
                'name',
                'medical_type_id',
                'currency_id',
                'amount',
                'date_from',
                'date_to',
            ] if field in values
        }
        if write_vals:
            self.linked_request_ids.write(write_vals)
        return result

    @api.model_create_multi
    def create(self, vals_list):
        allocations = super().create(vals_list)

        claim_lines = self.env["health.claim.line"].search([
            ("claim_id.employee_id", "in", allocations.employee_id.ids),
            ("medical_type_id", "in", allocations.medical_type_id.ids),
        ])
        claim_lines._compute_allocation_ids()
        claim_lines._compute_remaining_amount()

        return allocations