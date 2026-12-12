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
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class LateCheckinSettings(models.TransientModel):
    """Inherit the model to add fields"""

    _inherit = "res.config.settings"

    deduction_amount = fields.Float(
        config_parameter="employee_late_check_in.deduction_amount",
        help="How much amount need to be deducted if a employee was late",
        string="Deduction Amount",
    )
    maximum_minutes = fields.Char(
        config_parameter="employee_late_check_in.maximum_minutes",
        help="Maximum time limit a employee was considered as late",
        string="Maximum Late Minute",
    )
    late_check_in_after = fields.Char(
        config_parameter="employee_late_check_in.late_check_in_after",
        help="When should the late check-in count down starts.",
        string="Late Check-in Starts After",
    )
    deduction_type = fields.Selection(
        selection=[("minutes", "Per Minutes"), ("total", "Per Total")],
        config_parameter="employee_late_check_in.deduction_type",
        default="minutes",
        string="Deduction Type",
        help="Type of deduction, (If Per Minutes is chosen then for each "
        "minutes given amount is deducted, if Per Total is chosen then "
        "given amount is deducted from the total salary)",
    )

    ot_rounding_minutes = fields.Integer(
        string="OT Hours Rounding (Minutes)",
        related='company_id.ot_rounding_minutes', readonly=False,
        help="Define the rounding interval in minutes for OT hours (e.g., 5, 10, 15)."
    )

    # currency_id = fields.Many2one(
    #     "res.currency", default=lambda self: self.env.company.currency_id.id
    # )

    max_users = fields.Integer(
        config_parameter="cll_hr.max_users",
        help="Maximum users limit for mobile application",
        string="Maximum Users",
    )

    payslip_start_day = fields.Integer(
        string='Payslip Start Day',
        default=26,
        config_parameter='payroll.payslip_start_day',
        required=True
    )

    payslip_end_day = fields.Integer(
        string='Payslip End Day',
        default=25,
        config_parameter='payroll.payslip_end_day',
        required=True
    )


    @api.constrains('payslip_start_day', 'payslip_end_day')
    def _check_payslip_days(self):
        for record in self:
            if record.payslip_start_day < 1 or record.payslip_start_day > 31:
                raise ValidationError(_('Start day must be between 1 and 31'))
            if record.payslip_end_day < 1 or record.payslip_end_day > 31:
                raise ValidationError(_('End day must be between 1 and 31'))
            if record.payslip_start_day == record.payslip_end_day:
                raise ValidationError(_('Start day and end day must be different'))

    def set_values(self):
        res = super().set_values()
        params = self.env["ir.config_parameter"].sudo()
        values = {
            "deduction_amount": self.deduction_amount,
            "maximum_minutes": self.maximum_minutes,
            "late_check_in_after": self.late_check_in_after,
            "deduction_type": self.deduction_type,
            "max_users": self.max_users,
            "payroll.payslip_start_day": self.payslip_start_day,
            "payroll.payslip_end_day": self.payslip_end_day,
        }

        for key, val in values.items():
            params.set_param(key, val)

        return res

    @api.model
    def get_values(self):
        res = super().get_values()
        params = self.env['ir.config_parameter'].sudo()
        res.update({
            'max_users': params.get_int('max_users'),
            'payslip_start_day': params.get_int('payroll.payslip_start_day'),
            'payslip_end_day': params.get_int('payroll.payslip_end_day'),

        })
        return res
