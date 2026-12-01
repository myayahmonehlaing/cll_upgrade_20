# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from ..utils.tools import format_float_time


class OvertimeRequest(models.Model):
    _name = "overtime.request"
    _description = "Overtime Request"

    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string="Name", compute="_compute_name")

    employee_id = fields.Many2one(comodel_name="hr.employee", string="Employee", tracking =True,
                                  default=lambda self: self.env.user.employee_id,
                                  )
    employee_fingerprint = fields.Char(related="employee_id.fingerprintid", store=True)

    duty_from_dt = fields.Datetime(string="Duty From", tracking =True)
    duty_to_dt = fields.Datetime(string="Duty To", tracking =True)
    from_time_dt = fields.Datetime(string="OT From", tracking =True)
    to_time_dt = fields.Datetime(string="OT To", tracking =True)

    duration_float = fields.Float(
        string="Duration", compute="_compute_duration_float", store=True
    )
    description = fields.Text(string="Description", tracking =True)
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

    remark = fields.Text(string="Refused Reason", tracking=True)

    can_approve = fields.Boolean(compute="_compute_can_approve")
    first_approve = fields.Boolean(compute="_compute_first_approve")

    def _compute_can_approve(self):
        for record in self:
            record.can_approve = self.env.user.has_group('cll_hr.access_attendance_request')

    def _compute_first_approve(self):
        for record in self:
            record.first_approve = self.env.user.has_group('cll_hr.group_first_approval_access')

    @api.depends("from_time_dt", "to_time_dt")
    def _compute_duration_float(self):
        for record in self:
            if (
                record.from_time_dt
                and record.to_time_dt
                and record.to_time_dt > record.from_time_dt
            ):
                duration = record.to_time_dt - record.from_time_dt

                # Convert the duration to total minutes
                total_minutes = duration.total_seconds() / 60

                # Extract hours and minutes from total minutes
                hours = total_minutes // 60
                minutes = total_minutes % 60

                # Update the hour and min fields
                record.duration_float = hours + minutes / 60
                # record.duration_float = duration
            else:
                record.duration_float = 0.0

    @api.depends("from_time_dt", "employee_id", "duration_float")
    def _compute_display_name(self):
        for request in self:
            display_name = ""
            if request.from_time_dt:
                display_name = _(
                    "%s %s (%s)"
                    % (
                        request.employee_id.name,
                        format_float_time(request.duration_float),
                        str(request.from_time_dt.date()),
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
