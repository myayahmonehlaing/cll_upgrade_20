import calendar
from datetime import datetime, date

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HealthClaimLine(models.Model):
    _name = "health.claim.line"
    _inherit = ["analytic.mixin"]
    _description = "Health Claim Line"
    _check_company_auto = True

    medical_type_id = fields.Many2one(
        "health.claim.medical.type", string="Medical Type", check_company=True
    )
    claim_id = fields.Many2one("health.claim", string="Claim Form")
    company_id = fields.Many2one(
        "res.company", string="Company", related="claim_id.company_id", store=True
    )
    allocation_ids = fields.Many2many(
        "health.claim.allocation",
        string="Allocations",
        compute="_compute_allocation_ids",
        store=True,
    )
    product_id = fields.Many2one(
        "product.product",
        domain=[("can_be_expensed", "=", True)],
        string="Expense Category",
        check_company=True,
        compute="_compute_account_id",
        store=True,
    )
    name = fields.Char(string="Description")
    expense_date = fields.Date(string="Expense Date")
    account_id = fields.Many2one(
        comodel_name="account.account",
        string="COA",
        compute="_compute_account_id",
        store=True,
        readonly=False,
        check_company=True,
        domain="[('account_type', 'not in', ('asset_receivable', 'liability_payable', 'asset_cash', 'liability_credit_card'))]",
        help="An expense account is expected",
    )

    analytic_distribution = fields.Json("Analytic")
    currency_id = fields.Many2one(
        "res.currency", string="Currency", related="claim_id.currency_id", store=True
    )
    amount = fields.Monetary(currency_field="currency_id", string="Amount")
    remaining_amount = fields.Float(
        string="Remaining Allocation", compute="_compute_remaining_amount", store=True
    )

    # Add these new fields for proper currency conversion
    company_currency_id = fields.Many2one(
        "res.currency",
        string="Company Currency",
        related="company_id.currency_id",
        store=True,
    )

    amount_company_currency = fields.Monetary(
        string="Amount (Company Currency)",
        compute="_compute_amount_company_currency",
        store=True,
        currency_field="company_currency_id",
    )

    @api.onchange("medical_type_id")
    def _onchange_medical_type_id(self):
        """triggered when medical type changes to update product and account."""
        self._compute_account_id()

    @api.depends("medical_type_id", "company_id")
    def _compute_account_id(self):
        for _line in self:
            product_id = self.env["product.product"]
            line = _line.with_company(_line.company_id)
            if line.medical_type_id:
                product_id |= line.medical_type_id.product_id
                line.product_id = product_id
            account = product_id.product_tmpl_id._get_product_accounts()["expense"]
            if account:
                line.account_id = account

    @api.depends("amount", "currency_id", "expense_date", "company_currency_id")
    def _compute_amount_company_currency(self):
        for line in self:
            if line.currency_id and line.company_currency_id:
                if line.currency_id == line.company_currency_id:
                    line.amount_company_currency = line.amount
                else:
                    line.amount_company_currency = line.currency_id._convert(
                        line.amount,
                        line.company_currency_id,
                        line.company_id or self.env.company,
                        line.expense_date or fields.Date.today(),
                    )
            else:
                line.amount_company_currency = 0.0

    def _get_allocation_domain(self, employee, line):
        """Return the domain for allocations based on the current line's medical type and employee."""
        return [
            ("medical_type_id", "=", line.medical_type_id.id),
            ("state", "=", "validate"),
            ("date_from", "<=", line.expense_date),
            ("date_to", ">=", line.expense_date),
            ("currency_id", "=", line.claim_id.currency_id.id),
            # Employee mode
            ("employee_id", "=", employee.id)
        ]

    @api.depends(
        "medical_type_id",
        "expense_date",
        "claim_id.state",
        "claim_id.employee_id",
        "claim_id.currency_id",
    )
    def _compute_allocation_ids(self):
        """Compute the allocation_ids field based on the medical type, expense date, and employee."""
        for line in self:
            allocations = self.env["health.claim.allocation"].search(
                self._get_allocation_domain(line.claim_id.employee_id, line)
            )
            line.allocation_ids = allocations if allocations else False

    def _get_claimed_domain(self, line):
        """Return the domain for claimed lines. Extend this method for custom logic.

        When expense_date is set, the domain will match all claims in the same month.
        """
        if not line.allocation_ids:
            return False

        # Also, we need to ensure that we have allocation dates to compare against
        min_allocation_date = min(alloc.date_from for alloc in line.allocation_ids)
        max_allocation_date = max(alloc.date_to for alloc in line.allocation_ids)

        # normalize expense_date to a date object (handles string or date)
        exp_date = line.expense_date
        if isinstance(exp_date, str):
            exp_date = datetime.strptime(exp_date, "%Y-%m-%d").date()
        if not exp_date:
            # fallback to equality or empty domain if you prefer
            return [
                ("medical_type_id", "=", line.medical_type_id.id),
                ("claim_id.employee_id", "=", line.claim_id.employee_id.id),
                ("claim_id.state", "not in", ["cancel"]),
                ("currency_id", "=", line.currency_id.id),
            ]

        domain = [
            ("medical_type_id", "=", line.medical_type_id.id),
            ("claim_id.employee_id", "=", line.claim_id.employee_id.id),
            ("claim_id.state", "not in", ["cancel"]),
            ("currency_id", "=", line.currency_id.id),
            ("expense_date", ">=", min_allocation_date),
            ("expense_date", "<=", max_allocation_date),
        ]

        if line._origin:
            domain.append(("id", "!=", line._origin.id))
        return domain


    @api.depends(
        "medical_type_id",
        "claim_id.employee_id",
        "claim_id.state",
        "claim_id.currency_id",
        "allocation_ids.amount",
        "allocation_ids.date_from",
        "allocation_ids.date_to",
        "allocation_ids.state",
        "amount",
        "expense_date",
    )
    def _compute_remaining_amount(self):

        for line in self:
            total_allocation = sum(a.amount for a in line.allocation_ids
                                   .filtered(lambda a: a.state == "validate"))
            domain = self._get_claimed_domain(line)
            claimed = sum(
                self.env["health.claim.line"]
                .search(domain)
                .mapped("amount")
            ) if domain else 0
            line.remaining_amount = max(0.0, total_allocation - claimed)

    def _check_amount_not_exceed_remaining(self):
        for line in self:
            # Amount must be set and positive
            if not line.amount or line.amount <= 0:
                raise ValidationError(
                    "The claim amount must be greater than zero."
                )

            # Amount must not exceed remaining allocation
            if line.amount and line.amount > line.remaining_amount:
                raise ValidationError(
                    "Insufficient Balance"
                )
            # Optionally, prevent editing if claim is not in draft
            if line.claim_id.state not in ["draft", "submit"]:
                raise ValidationError(
                    "You cannot modify claim lines unless the claim is in draft or submit state."
                )

    @api.constrains("remaining_amount")
    def _check_remaining_amount(self):
        for line in self:
            if line.remaining_amount < 0:
                raise ValidationError(
                    "Insufficient Balance"
                )

    def action_view_claim(self):
        """Action to view the related claim form."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "view_mode": "form",
            "views": [[False, "form"]],
            "res_model": "health.claim",
            "target": "current",
            "res_id": self.claim_id.id,
        }

    def write(self, vals):
        res = super().write(vals)
        self._check_amount_not_exceed_remaining()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        res._check_amount_not_exceed_remaining()
        return res
