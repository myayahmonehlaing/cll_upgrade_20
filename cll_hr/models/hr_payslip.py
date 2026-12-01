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
import pytz
from datetime import date ,datetime, time
from odoo import api, fields, models, Command,_
from odoo.exceptions import UserError, ValidationError
from odoo.tools.safe_eval import safe_eval
from dateutil.relativedelta import relativedelta
import json


PARAM_PIT = "cll_hr.pit_variables"



class Payslip(models.Model):
    """Inherit the model to add fields and functions"""

    _inherit = "hr.payslip"

    input_line_ids = fields.One2many(
        "hr.payslip.input",
        "payslip_id",
        string="Payslip Inputs",
        compute="_compute_input_line_ids",
        store=True,
        readonly=False,
    )
    overtime_hours = fields.Integer("Basic OT Hours",compute="_compute_overtime_hours",
        store=True,
        readonly=False,)
    bonus_amount = fields.Float("Bonus Amount")

    pit_line_ids = fields.One2many(
        "hr.payslip.pit.line",
        "payslip_id",
        string="Payslip PIT",
    )
    can_view_payslip_attachment = fields.Boolean(string="View Payslip Attachment", default=False, copy=False)

    @api.depends('employee_id')
    def _compute_overtime_hours(self):
        for slip in self:
            slip.overtime_hours = slip.employee_id.default_overtime_hours

    @api.depends('employee_id', 'version_id', 'struct_id', 'date_from', 'date_to', 'struct_id')
    def _compute_input_line_ids(self):
        super()._compute_input_line_ids()
        for slip in self:
            late_check_in_ids = (
                self.env["hr.late.check.in"]
                .search(
                    [
                        ("employee_id", "=", slip.employee_id.id),
                        ("date", "<=", slip.date_to),
                        ("date", ">=", slip.date_from),
                        ("state", "=", "approved"),
                    ]
                )
                .filtered(lambda lci: lci.penalty_amount > 0.00)
            )

            # input_type_id = self.env["hr.payslip.input.type"].search(
            #     [("code", "=", "LATE")]
            # )
            # if late_check_in_ids:
            #     input_line_vals = []
            #     input_line_vals.append(
            #         Command.create(
            #             {
            #                 "name": "Late Check IN",
            #                 "amount": sum(late_check_in_ids.mapped("penalty_amount")),
            #                 "input_type_id": input_type_id.id,
            #             }
            #         )
            #     )
            #     slip.update({"input_line_ids": input_line_vals})

    def _get_overtime_hours(self, start_date=False, end_date=False, employee_id=False):

        domain = []
        if start_date and end_date:
            domain = [
                "|",
                "&",
                ("from_time_dt", "<=", end_date),
                ("from_time_dt", ">=", start_date),
                "&",
                ("to_time_dt", "<=", end_date),
                ("to_time_dt", ">=", start_date),
            ]

        # Add employee_id condition if provided
        if employee_id:
            if domain:
                domain = [
                    "&"
                ] + domain  # Ensure that the employee_id condition is combined correctly
            domain.append(("employee_id", "=", employee_id.id))

            return (
                self.env["overtime.request"]
                .search(domain)
                .filtered(lambda ot: ot.state == "approve")
                .mapped("duration_float")
            )

    def _get_worked_day_lines(self, domain=None, check_out_of_contract=True):
        """
        :returns: a list of dict containing the worked days values that should be applied for the given payslip
        """

        self.ensure_one()
        res = super()._get_worked_day_lines(domain, check_out_of_contract)
        version = self.version_id

        # ===================== OUT OF CONTRACT CALCULATION =====================
        reference_calendar = self._get_out_of_contract_calendar()
        if reference_calendar:
            res = self._get_worked_day_lines_values(domain=domain)
            if not check_out_of_contract:
                return res

            # If the contract doesn't cover the whole month, create
            # worked_days lines to adapt the wage accordingly
            out_days, out_hours = 0, 0
            reference_calendar = self._get_out_of_contract_calendar()
            if self.date_from < version.date_start:
                start = fields.Datetime.to_datetime(self.date_from)
                stop = fields.Datetime.to_datetime(version.date_start) + relativedelta(days=-1, hour=23, minute=59)
                out_time = reference_calendar.get_work_duration_data(start, stop, compute_leaves=False,
                                                                     domain=['|', ('work_entry_type_id', '=', False),
                                                                             ('work_entry_type_id.is_leave', '=',
                                                                              False)])
                adjust_days = adjust_hours = 0
                if not self.date_from.month == version.date_start.month:
                    adjust_days = 30 - (self.date_from + relativedelta(day=31)).day
                    adjust_hours = (adjust_days * out_time['hours'] / out_time['days'])
                out_days += out_time['days'] + adjust_days
                out_hours += out_time['hours'] + adjust_hours
            if version.date_end and version.date_end < self.date_to:
                start = fields.Datetime.to_datetime(version.date_end) + relativedelta(days=1)
                stop = fields.Datetime.to_datetime(self.date_to) + relativedelta(hour=23, minute=59)
                out_time = reference_calendar.get_work_duration_data(start, stop, compute_leaves=False,
                                                                     domain=['|', ('work_entry_type_id', '=', False),
                                                                             ('work_entry_type_id.is_leave', '=',
                                                                              False)])
                out_days += out_time['days']
                out_hours += out_time['hours']

            work_entry_type = self.env.ref('hr_payroll.hr_work_entry_type_out_of_contract', raise_if_not_found=False)
            if work_entry_type and (out_days or out_hours):
                res.append({
                    'sequence': work_entry_type.sequence,
                    'work_entry_type_id': work_entry_type.id,
                    'number_of_days': out_days,
                    'number_of_hours': out_hours,
                })

        # ===================== OVERTIME CALCULATION =====================
        slip_tz = pytz.timezone(reference_calendar.tz)
        utc = pytz.timezone("UTC")
        date_from = (
            slip_tz.localize(datetime.combine(self.date_from, time.min))
            .astimezone(utc)
            .replace(tzinfo=None)
        )
        date_to = (
            slip_tz.localize(datetime.combine(self.date_to, time.max))
            .astimezone(utc)
            .replace(tzinfo=None)
        )
        work_entry_type = self.env.ref("cll_hr.overtimepay_work_entry_type", False)

        overtime_hours = sum(self._get_overtime_hours(
            start_date=date_from, end_date=date_to, employee_id=self.employee_id
        ))
        if overtime_hours:
            res.append(
                {
                    "sequence": work_entry_type.sequence,
                    "work_entry_type_id": work_entry_type.id,
                    "number_of_hours": overtime_hours,
                }
            )

        return res



    def _get_period_name(self, cache):
        period_name = super()._get_period_name(cache)

        if self.employee_id.schedule_pay or self.employee_id.structure_type_id.default_schedule_pay == 'monthly':
            period_name = self._format_date_cached(cache, self.date_to, "MMMM Y")

        return period_name

    def _get_pit_dict(self):
        return json.loads(
            self.env['ir.config_parameter'].sudo().get_str(
                PARAM_PIT,
                '{"variable":["NPIT","PIT"],"month_range":[4,3]}'
            )
        )

    def _get_localdict(self):
        localdict = super()._get_localdict()
        pit_dict = self._get_pit_dict()

        paid_pits = {
            code: [0.0, 0]
            for code in pit_dict.get('variable', [])
        }
        if self.pit_line_ids :
            paid_pits.update({
                line.code: [line.amount, line.month_count]
                for line in self.pit_line_ids
                if line.code
            })

        localdict.update({
            'paid_pits': paid_pits ,
        })
        return localdict

    def compute_sheet(self):
        payslips = self.filtered(lambda s: s.state in ('draft', 'verify'))

        # remove old automatic PIT lines
        payslips.mapped('pit_line_ids').filtered(
            lambda l: l.automatic
        ).with_context(skip_automatic=True).unlink()

        pit_dict = self._get_pit_dict()

        def _fy_start(d):
            start_month = pit_dict['month_range'][0]  # e.g. 4 for April
            if d.month >= start_month:
                return date(d.year, start_month, 1)
            return date(d.year - 1, start_month, 1)

        for payslip in payslips:

            if payslip.pit_line_ids:
                continue

            fy_start = _fy_start(payslip.date_to)
            prev_payslip = self.env['hr.payslip'].search([
                ('employee_id', '=', payslip.employee_id.id),
                ('state', 'in', ['done', 'paid']),
                ('date_to', '>=', fy_start),  # same fiscal year only
                ('date_from', '>=', payslip.date_from - relativedelta(months=1)),  # before current payslip
                ('date_to', '<=',payslip.date_to - relativedelta(months=1)),  # before current payslip
            ], order='date_to desc', limit=1)

            commands = [Command.clear()]

            if prev_payslip :
                for code in pit_dict.get('variable', []):
                    total = abs(
                        sum(prev_payslip.line_ids.filtered(lambda l: l.code == code).mapped("total"))
                    ) +  sum(prev_payslip.pit_line_ids.filtered(lambda l: l.code == code).mapped("amount"))

                    if total:
                        commands.append(Command.create({
                            'name': f'Accumulated {code}',
                            'code': code,
                            'amount': abs(total),
                            'automatic': True,

                        }))

                payslip.pit_line_ids = commands

        return  super().compute_sheet()


class PayslipPIT(models.Model):
    """Inherit the model to add fields and functions"""

    _name = "hr.payslip.pit.line"
    _description = 'PayslipPIT'

    name = fields.Char(string="Name")
    payslip_id = fields.Many2one('hr.payslip', string="Payslip")
    code = fields.Char(string="Code")
    amount = fields.Float(string="Amount")
    month_count = fields.Integer(string="Month Count", compute="_compute_count",store=True)
    automatic = fields.Boolean(string="Automatic",default=False)

    sql_constraints = [
        (
            'unique_payslip_code',
            'unique(payslip_id, code)',
            'A PIT code must be unique per payslip.'
        ),
    ]

    def unlink(self):
        for record in self:
            if record.automatic and not self.env.context.get('skip_automatic'):
                raise UserError(_('You can not delete automatic PIT Lines.'))
        return super().unlink()

    @api.depends('payslip_id.date_from')
    def _compute_count(self):
        for record in self:
            pit_dict = record.payslip_id._get_pit_dict()
            if record.payslip_id.date_to:
                record.month_count = ((record.payslip_id.date_to.month - pit_dict['month_range'][0]) % 12)

