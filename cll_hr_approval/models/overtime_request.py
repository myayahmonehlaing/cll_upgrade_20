# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class OvertimeRequest(models.Model):
    _name = "overtime.request"
    _inherit = ["overtime.request", "approval.mixin"]
    _order = "id desc"

    state = fields.Selection(
        selection_add=[("submit", "Submitted for Approval")], tracking=True
    )

    approval_activity = "cll_hr_approval.mail_activity_data_overtime_approval"
    can_edit = fields.Boolean(compute="_compute_can_edit")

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
        rec = super().default_get(fields_list)
        if "use_approval" in fields_list:
            rec["use_approval"] = True
        return rec

    def _compute_use_approval(self):
        """Compute whether to use approval workflow based on company settings"""
        for request in self:
            request.use_approval = True

    @api.ondelete(at_uninstall=False)
    def _unlink_except_posted_or_approved(self):
        """Prevent deletion of posted or approved claims"""
        for request in self:
            if request.state in {"done", "approve"}:
                raise UserError(_("You cannot delete a posted or approved request."))

    def action_confirm(self):
        """Action to reset the request to draft state."""
        for request in self:
            if request.state not in {"approve"}:
                request.do_reset_approval()
                request.state = "confirm"

    def do_refuse(self, reason, approver=None):
        record = super().do_refuse(reason, approver=approver)
        self.write({"remark": reason})
        return record

    def action_draft(self):
        """Action to reset the request to draft state."""
        for request in self:
            request.do_reset_approval()
            request.state = "confirm"

    def action_cancel(self):
        for request in self:
            if request.approver_ids.filtered(
                lambda approver: approver.status == 'approve'
            ):
                raise UserError(
                    _("You cannot cancel this request because at least one approver has already approved it."))

            request.do_reset_approval()
            request.state = "cancel"