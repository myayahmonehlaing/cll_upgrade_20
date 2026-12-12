# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2023-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Mohamed Muzammil VP (odoo@cybrosys.com)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
############################################################################.

from odoo import api, fields, models
from odoo.exceptions import UserError

class LateCheckIn(models.Model):
    """Model to store late check-in records"""

    _name = "hr.late.check.in"
    _description = "HR Late Check In"

    name = fields.Char(
        readonly=True, string="Name", help="Reference number of the record"
    )
    employee_id = fields.Many2one(
        "hr.employee", string="Employee", help="Late employee"
    )
    late_minutes = fields.Integer(
        string="Late Minutes",
        help="The field indicates the number of " "minutes the worker is late.",
    )
    date = fields.Date(string="Date", help="Current date")
    penalty_amount = fields.Float(
        compute="_compute_penalty_amount",
        help="Amount needs to be deducted",
        string="Amount",
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("approved", "Approved"),
            ("refused", "Refused"),
            ("deducted", "Deducted"),
        ],
        string="State",
        default="draft",
        help="State of the record",
    )
    attendance_id = fields.Many2one(
        "hr.attendance", string="Attendance", help="Attendence of the employee"
    )
    note = fields.Char("Description")

    @api.model
    def create(self, vals_list):
        """Create a sequence for the model"""
        vals_list["name"] = (
            self.env["ir.sequence"].next_by_code("hr.late.check.in") or "/"
        )
        return super(LateCheckIn, self.sudo()).create(vals_list)

    def unlink(self):
        for record in self:
            if record.state == 'approved':
                raise UserError('You cannot delete a record that is in the approved state.')
        return super(LateCheckIn, self).unlink()

    # def _compute_penalty_amount(self):
    #     """Compute the penalty amount if the employee was late"""
    #     for rec in self:
    #         amount = float(self.env['ir.config_parameter'].sudo().get_param(
    #             'deduction_amount'))
    #         rec.penalty_amount = amount
    #         if self.env['ir.config_parameter'].sudo().get_param(
    #                 'deduction_type') == 'minutes':
    #             rec.penalty_amount = amount * rec.late_minutes
    def _get_deduction_amount(self, late_mins: int, job_grade=0):
        return (
            self.env["hr.late.deduction"]
            .sudo()
            .search([("job_gid", "=", job_grade)])
            .filtered(lambda ld: ld.start_from < late_mins <= ld.start_to)
            .deduct_amount
        )

    def _compute_penalty_amount(self):
        """Compute the penalty amount if the employee was late"""
        for rec in self:
            amount = self._get_deduction_amount(
                job_grade=rec.employee_id.job_grd.id, late_mins=rec.late_minutes
            )
            rec.penalty_amount = amount
            if (
                self.env["ir.config_parameter"].sudo().get_param("late_deduction_type")
                == "minutes"
            ):
                rec.penalty_amount = amount * rec.late_minutes

    def approve(self):
        """Change state to approved when approve button clicks"""
        self.state = "approved"
        max_limit = (
                int(self.env["ir.config_parameter"].sudo().get_param("maximum_minutes"))
                or 0
        )
        for rec in self:
            leave_status_id = (
                self.env["hr.work.entry.type"]
                .sudo()
                .search([("code", "=", "ABSENT90")])
            )
            leave_type_new = (
                self.env["hr.leave.type"]
                .sudo()
                .search(
                    [
                        ("work_entry_type_id", "=", leave_status_id.id),
                        ("company_id", "=", rec.employee_id.company_id.id),
                    ]
                )
            )
            if rec.late_minutes > max_limit and not rec.employee_id.job_grd.non_absent:
                self.env["hr.leave"].sudo().create(
                    {
                        "name": "Leave Absent from Late Check In",
                        "employee_id": rec.employee_id.id,
                        "holiday_status_id": leave_type_new.id,
                        "payslip_state": 'done',
                        "request_unit_half": True,
                        "request_date_from": rec.attendance_id.check_in.date(),
                    }
                )

    def reject(self):
        """Change state refused when refuse button clicks"""
        self.state = "refused"

    def action_refuse(self, reason):
        for late in self:
            late.write({"state": "refused", "note": reason})

    def action_approve(self):
        for late in self:
            late.state = "approved"


class LateDeduction(models.Model):
    """Inherit the module to add fields and methods"""

    _name = "hr.late.deduction"
    _inherit = ["mail.thread"]
    _description = "Late Deduction"

    name = fields.Char(string="Late Deduction11", compute="_compute_description")
    start_from = fields.Integer(string="Time Duration")
    start_to = fields.Integer()
    deduct_amount = fields.Float(string="Deduction Amount")
    job_gid = fields.Many2one("hr.job.grade", string="Job Grade")

    def _compute_description(self):
        for rec in self:
            rec.name = f"{rec.job_gid.name} late deduction from {rec.start_from} to {rec.start_to}"
