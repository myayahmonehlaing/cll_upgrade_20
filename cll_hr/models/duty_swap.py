# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class DutySwap(models.Model):
    _name = "duty.swap"
    _description = "Duty Swap Model"

    _inherit = ["mail.thread", "mail.activity.mixin"]

    employee1_id = fields.Many2one(comodel_name="hr.employee", string="From Employee", tracking =True,
                            default = lambda self: self.env.user.employee_id)
    employee2_id = fields.Many2one(comodel_name="hr.employee", string="To Employee", tracking =True)
    from_start_dt_start1 = fields.Datetime(string="Original Duty Start", tracking =True)
    from_start_dt_end1 = fields.Datetime(string="Original Duty End", tracking =True)

    off_start_dt_start1 = fields.Datetime(string="Off Start", tracking =True)
    off_start_dt_end1 = fields.Datetime(string="Off End", tracking =True)

    from_start_dt_start2 = fields.Datetime(string="Duty Change Start", tracking =True)
    from_start_dt_end2 = fields.Datetime(string="Duty Change End", tracking =True)

    to_start_dt_start1 = fields.Datetime(string="Duty Start", tracking =True)
    to_start_dt_end1 = fields.Datetime(string="Duty End", tracking =True)

    off_start_dt_start2 = fields.Datetime(string="Off Start -2", tracking =True)
    off_start_dt_end2 = fields.Datetime(string="Off End -2", tracking =True)

    to_start_dt_start2 = fields.Datetime(string="Swap Start", tracking =True)
    to_start_dt_end2 = fields.Datetime(string="Swap End", tracking =True)

    state = fields.Selection(
        selection=[
            ("confirm", "To Approve"),
            ("approve1", "Second Approval"),
            ("approve", "Approved"),
            ("refuse", "Refused"),
            ("cancel", "Cancelled"),
        ],
        string="Status",
        default="confirm",
        tracking=True,
    )

    is_swap = fields.Boolean(string="Duty Swap", default=False)

    note = fields.Text(string="Note", tracking =True)

    remark = fields.Text(string="Refused Reason", tracking=True)

    can_approve = fields.Boolean(compute="_compute_can_approve")

    first_approve = fields.Boolean(compute="_compute_first_approve")

    def _compute_can_approve(self):
        for record in self:
            record.can_approve = self.env.user.has_group('cll_hr.access_attendance_request')

    def _compute_first_approve(self):
        for record in self:
            record.first_approve = self.env.user.has_group('cll_hr.group_first_approval_access')

    @api.depends("from_start_dt_start1", "employee1_id")
    def _compute_display_name(self):
        for request in self:
            display_name = ""
            if request.from_start_dt_start1:
                display_name = _(
                    "Duty Swap for %s (%s)"
                    % (
                        request.employee1_id.name,
                        str(request.from_start_dt_start1.date()),
                    )
                )
                if request.is_swap:
                    display_name = _(
                        "Duty Swap from %s to %s (%s)"
                        % (
                            request.employee1_id.name,
                            request.employee2_id.name,
                            str(request.from_start_dt_start1.date()),
                        )
                    )
            request.display_name = display_name

    def action_validate(self, vals={}):
        if self.state == "approve1":
            if vals:
                self.update(vals)
            self.state = "approve"
        return

    def action_approve(self):
        if self.state == "confirm":
            self.state = "approve1"
        return

    def action_refuse(self):
        if self.state != "refuse":
            self.state = "refuse"
        return

    def action_cancel(self):
        if self.state == "confirm":
            self.state = "cancel"
        return
