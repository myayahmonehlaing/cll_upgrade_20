# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class DutySwap(models.Model):
    _name = "duty.change"
    _inherit = ["duty.change", "approval.mixin"]
    _description = "Duty Changes Request"

    _order = "id desc"

    state = fields.Selection(
        selection_add=[("submit", "To Approve"),("approve", "Approve"), ("done",)],
        tracking=True,
    )

    approval_activity = "cll_hr_approval.mail_activity_data_duty_change_approval"
    can_edit = fields.Boolean(compute="_compute_can_edit")


    def action_approver_approve(self):
        res = super().action_approver_approve()
        for rec in self:
            rec._apply_schedule_if_fully_approved()
        return res

    def _apply_schedule_if_fully_approved(self):
        self.ensure_one()
        if self.state in ("refuse", "cancel"):
            return
        lines = self.approver_ids
        if not lines or any(l.status != "approve" for l in lines):
            # at least one approver signed, but not all
            if any(l.status == "approve" for l in lines) and self.state == "submit":
                self.state = "approve1"
            return
        self._apply_to_schedule()
        self.state = "approve"
        self._refresh_attendance_metrics()

    def _compute_can_edit(self):
        for record in self:
            record.can_edit = (record.state in ['draft', 'submit'] and (
                    (record.create_uid == self.env.user and
                     not any(
                         record.approver_ids.filtered(lambda approver: approver.status == 'approve')))
                    or self.env.user.has_group("cll_hr.group_hr_attendance_hr_manager")
            ))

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
        for record in self:
            if record.state in {"done", "approve"}:
                raise UserError(_("You cannot delete a posted or approved request."))

    def action_draft(self):
        """Action to reset the request to draft state."""
        for record in self:
            record.do_reset_approval()
            record.state = "confirm"

    def do_refuse(self, reason, approver=None):
        record = super().do_refuse(reason, approver=approver)
        self.write({"remark": reason})
        return record

    def action_cancel(self):
        for request in self:
            if request.approver_ids.filtered(
                    lambda approver: approver.status == 'approve'
            ):
                raise UserError(
                    _("You cannot cancel this request because at least one approver has already approved it."))

            request.do_reset_approval()
            request.state = "cancel"