# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
from odoo import models, fields, api, exceptions, _
from odoo.exceptions import UserError, ValidationError, AccessError


class HrAttendanceStatus(models.Model):
    _name = "hr.attendance.type"
    _description = "Attendance Type"

    name = fields.Char("Name", required=True)
    active = fields.Boolean(
        "Active",
        default=True,
        help="If the active field is set to false, it will allow you to hide the time off type without removing it.",
    )
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda self: self.env.company
    )

    attendance_entry = fields.Selection(
        [("check_in", "Check In"), ("check_out", "Check Out"), ("both", "Both")],
        default="both",
        string="Attendance",
        required=True,
    )
