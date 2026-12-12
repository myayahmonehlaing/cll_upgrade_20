# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrAttendanceRequest(models.Model):
    _name = "hr.attendance.request"
    _inherit = ["hr.attendance.request", "approval.mixin"]

    state = fields.Selection(
        selection_add=[("submit", "Submitted for Approval"), ("refuse",)], tracking=True
    )

    approval_activity = "cll_hr_approval.mail_activity_data_attendance_approval"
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
        record = super().default_get(fields_list)
        if "use_approval" in fields_list:
            record["use_approval"] = True
        return record

    def _compute_use_approval(self):
        """Compute whether to use approval workflow based on company settings"""
        for attandance_req in self:
            attandance_req.use_approval = True

    @api.ondelete(at_uninstall=False)
    def _unlink_except_posted_or_approved(self):
        """Prevent deletion of posted or approved claims"""
        for attandance_req in self:
            if attandance_req.state in {"done", "approve"}:
                raise UserError(_("You cannot delete a posted or approved request."))

    def action_draft(self):
        """Action to reset the request to draft state."""
        for attandance_req in self:
            attandance_req.do_reset_approval()
            attandance_req.state = "draft"

    def action_approver_approve(self):
        """Action to approve approver status"""
        for attandance_req in self.filtered(lambda s: s.state == "submit"):
            record = attandance_req.action_approve()
            if record:
                attandance_req.write(
                    {
                        "state": "validate1",
                        "approval_date": fields.Date.context_today(attandance_req),
                    }
                )

    def do_refuse(self, reason, approver=None):
        record = super().do_refuse(reason,approver=approver)
        self.write({"remark": reason})
        return record

    def action_cancel(self):
        for attandance_req in self:
            if attandance_req.approver_ids.filtered(
                lambda approver: approver.status == 'approve'
            ):
                raise UserError(
                    _("You cannot cancel this request because at least one approver has already approved it."))

            attandance_req.do_reset_approval()
            attandance_req.state = "cancel"