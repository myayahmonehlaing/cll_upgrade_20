from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import clean_context


class HealthClaimForm(models.Model):
    _name = "health.claim"
    _inherit = ["mail.thread", "mail.activity.mixin", "approval.mixin"]
    _description = "Health Claim"

    approval_activity = "cll_health_claim.mail_activity_data_health_approval"

    @api.model
    def _default_employee_id(self):
        employee = self.env.user.employee_id
        if not employee and not self.env.user.has_group(
            "cll_health_claim.group_health_claim_user"
        ):
            raise ValidationError(
                _("The current user has no related employee. Please, create one.")
            )
        return employee

    name = fields.Char(string="Description", default=lambda self: _("New"))
    employee_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Employee",
        compute="_compute_employee_id",
        precompute=True,
        store=True,
        readonly=False,
        required=True,
        default=_default_employee_id,
        tracking=True,
    )

    manager_id = fields.Many2one(
        "hr.employee",
        string="Manager",
        related="employee_id.parent_id"
    )

    department_id = fields.Many2one(
        "hr.department",
        string="Department",
        compute="_compute_department_id",
        store=True,
    )

    fingerprint_id = fields.Char(
        related="employee_id.x_studio_fingerprint_id", string="Fingerprint ID"
    )

    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda self: self.env.company
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.company.currency_id,
    )
    amount_total = fields.Monetary(
        currency_field="currency_id",
        string="Total Amount",
        compute="_compute_amount_total",
        store=True,
    )
    claim_line_ids = fields.One2many(
        "health.claim.line", "claim_id", string="Claim Lines", copy=True
    )
    state = fields.Selection(
        [
            ("draft", "To Submit"),
            ("submit", "To Approve"),
            ("approve", "Approved"),
            ("post", "Posted"),
            ("done", "Done"),
            ("cancel", "Refused"),
        ],
        default="draft",
        tracking=True,
        compute="_compute_state",
        copy=False,
        index=True,
        store=True,
    )

    journal_id = fields.Many2one(
        "account.journal",
        string="Journal",
        domain="[('type', '=', 'purchase')]",
        default=lambda self: self.env.company.health_claim_journal_id,
    )

    journal_entry_count = fields.Integer(
        string="Journal Entries", compute="_compute_journal_entry_count"
    )

    account_move_ids = fields.One2many(
        string="Journal Entries",
        comodel_name="account.move",
        inverse_name="claim_id",
        readonly=True,
    )

    payment_state = fields.Selection(
        selection=lambda self: self.env["account.move"]
        ._fields["payment_state"]
        ._description_selection(self.env),
        string="Payment Status",
        compute="_compute_from_account_move_ids",
        store=True,
        readonly=True,
        copy=False,
        tracking=True,
    )

    amount_residual = fields.Monetary(
        string="Amount Due",
        currency_field="currency_id",
        compute="_compute_from_account_move_ids",
        store=True,
        readonly=True,
    )

    facility_id = fields.Many2one(
        comodel_name="res.facility",
        string="Facility",
    )

    notes = fields.Text(string="Notes")
    active = fields.Boolean(string="Active", default=True)

    use_facility = fields.Boolean(compute="_compute_use_facility")

    can_edit = fields.Boolean(compute="_compute_can_edit")

    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')

    accounting_date = fields.Date(string="Accounting Date", compute='_compute_accounting_date', store=True)

    @api.depends('account_move_ids.date')
    def _compute_accounting_date(self):
        for sheet in self.filtered('account_move_ids'):
            sheet.accounting_date = sheet.account_move_ids[:1].date

    def _compute_can_edit(self):
        for record in self:
            record.can_edit = self.env.user.has_group(
                "cll_health_claim.group_health_claim_edit"
            )

    @api.depends("company_id")
    def _compute_use_facility(self):
        for record in self:
            record.use_facility = (
                record.company_id.use_facility_code_to_determine_prefix
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New") or not vals.get("name"):
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cll.health.claim"
                ) or _("New")

        return super().create(vals_list)



    @api.depends("account_move_ids", "payment_state")
    def _compute_state(self):
        for claim in self:
            if claim.payment_state != "not_paid":
                claim.state = "done"
            elif claim.account_move_ids:
                claim.state = "post"
            elif claim.user_status == "submit":
                claim.state = "submit"
            elif not claim.account_move_ids:
                if claim.approver_ids and all(
                    approver.status == "approve" for approver in claim.approver_ids
                ):
                    claim.state = "approve"

    @api.depends("account_move_ids.payment_state", "account_move_ids.amount_residual")
    def _compute_from_account_move_ids(self):
        for claim in self:
            # Only one move is created when the expenses are paid by the employee
            if claim.account_move_ids:
                claim.amount_residual = sum(
                    claim.account_move_ids.mapped("amount_residual")
                )
                claim.payment_state = claim.account_move_ids[:1].payment_state
            else:
                claim.amount_residual = 0.0
                claim.payment_state = "not_paid"

    def action_register_payment(self):
        """Action to register payment for the claim."""
        return self.account_move_ids.with_context(
            default_partner_bank_id=(
                self.account_move_ids.partner_bank_id.id
                if len(self.account_move_ids.partner_bank_id.ids) <= 1
                else None
            )
        ).action_register_payment()

    def _compute_journal_entry_count(self):
        for claim in self:
            claim.journal_entry_count = self.env["account.move"].search_count(
                [("claim_id", "=", claim.id)]
            )

    def action_view_journal_entries(self):
        """Action to view journal entries related to the claim."""
        action = self.env["ir.actions.actions"]._for_xml_id(
            "account.action_move_out_invoice_type"
        )
        action["domain"] = [("claim_id", "=", self.id)]
        action["context"] = {"default_claim_id": self.id}
        return action

    @api.depends("employee_id")
    def _compute_department_id(self):
        for claim in self:
            claim.department_id = (
                claim.employee_id.department_id if claim.employee_id else False
            )

    @api.depends("claim_line_ids.amount")
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = sum(line.amount for line in rec.claim_line_ids)

    def _prepare_invoice_line(self, line):
        """Prepare a single invoice line dict from a claim line."""
        return (
            0,
            0,
            {
                "name": line.name or line.product_id.name,
                "product_id": line.product_id.id,
                "quantity": 1,
                "price_unit": line.amount,
                "account_id": line.account_id.id,
                "analytic_distribution": line.analytic_distribution,
            },
        )

    def _prepare_invoice_vals(self):
        """Prepare invoice values for account.move creation."""
        self.ensure_one()
        invoice_lines = [
            self._prepare_invoice_line(line) for line in self.claim_line_ids
        ]
        return {
            "facility_id": self.facility_id.id,
            "claim_id": self.id,
            "journal_id": self.journal_id.id,
            "partner_id": self.employee_id.work_contact_id.id,
            "move_type": "in_invoice",
            "currency_id": self.currency_id.id,
            "company_id": self.company_id.id,
            "date": self.accounting_date or max(self.claim_line_ids.filtered(lambda exp: exp.expense_date).mapped('expense_date'), default=fields.Date.context_today(self)),
            "invoice_date": self.accounting_date or fields.Date.context_today(self),
            "invoice_origin": self.name,
            "invoice_line_ids": invoice_lines,
        }

    def action_post_entry(self):
        """Action to post the journal entries for the claim."""
        for claim in self:
            if not claim.claim_line_ids:
                raise UserError("Claim must contain at least one line.")
            invoice_vals = claim._prepare_invoice_vals()
            invoice = self.env["account.move"].create(invoice_vals)
            invoice.action_post()
            claim.write({"state": "post"})
            claim.message_post(body=_("Invoice generated %(name)s", name=invoice.name))

    def action_submit(self):
        """Action to submit the claim for approval."""
        for claim in self:
            if not claim.claim_line_ids:
                raise UserError("Claim must contain at least one line.")
            claim.claim_line_ids._compute_allocation_ids()
            claim.claim_line_ids._compute_remaining_amount()
            claim.claim_line_ids._check_amount_not_exceed_remaining()
            claim.process_approval_create(amount=claim.amount_total)
            claim.do_submit()

    # def write(self, vals):
    #     """Override write method to handle state changes and recompute related lines."""
    #     if "state" in vals and vals.get("state") not in ["approve", "post", "done"]:
    #         self._recompute_related_lines()
    #     return super().write(vals)

    def action_draft(self):
        """Action to reset the claim to draft state."""
        for claim in self:
            claim.do_reset_approval()
            claim._do_reverse_moves()
            claim.update({"state": "draft", "accounting_date": False})

    def _recompute_related_lines(self):
        """Recompute remaining amounts for all lines of this employee and medical types in this claim."""
        for claim in self:
            medical_type_ids = claim.claim_line_ids.mapped("medical_type_id").ids
            lines = self.env["health.claim.line"].search(
                [
                    ("claim_id.employee_id", "=", claim.employee_id.id),
                    ("medical_type_id", "in", medical_type_ids),
                ]
            )
            lines._compute_remaining_amount()

    @api.model
    def default_get(self, fields_list):
        """Overwrite for default value of company setting approval usage flag"""
        res = super().default_get(fields_list)
        if "use_approval" in fields_list:
            res["use_approval"] = True
        return res

    def _compute_use_approval(self):
        """Compute whether to use approval workflow based on company settings"""
        for record in self:
            record.use_approval = True

    @api.ondelete(at_uninstall=False)
    def _unlink_except_posted_or_approved(self):
        """Prevent deletion of posted or approved claims"""
        for claim in self:
            if claim.state in {"done", "approve"}:
                raise UserError(_("You cannot delete a posted or approved claim."))

    def action_cancel(self):
        """Action to cancel the claim."""
        for claim in self:
            if claim.state == "done":
                raise UserError(_("You cannot cancel a done claim."))
            if claim.approver_ids.filtered(
                lambda approver: approver.status == 'approve'
            ):
                raise UserError(
                    _("You cannot cancel this request because at least one approver has already approved it."))
            claim.do_reset_approval()
            claim.state = "cancel"
            claim.message_post(body=_("Claim has been cancelled."))


    def _do_reverse_moves(self):
        self = self.with_context(clean_context(self.env.context))
        moves = self.account_move_ids
        if moves:
            moves_sudo = self.sudo().account_move_ids
            draft_moves_sudo = moves_sudo.filtered(lambda m: m.state == 'draft')
            non_draft_moves_sudo = moves_sudo - draft_moves_sudo
            non_draft_moves_sudo._reverse_moves(
                default_values_list=[{'invoice_date': fields.Date.context_today(move), 'ref': False} for move in non_draft_moves_sudo],
                cancel=True
            )
            draft_moves_sudo.unlink()
