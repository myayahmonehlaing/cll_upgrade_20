from odoo import api, fields, models, Command
from datetime import date, datetime, time
from dateutil.relativedelta import relativedelta


class PayslipRun(models.Model):
    _inherit = "hr.payslip.run"

    def _get_payslip_period_config(self):
        """Get the configured start and end days from system parameters"""
        ir_config_parameter = self.env["ir.config_parameter"].sudo()
        start_day = int(ir_config_parameter.get_int('payroll.payslip_start_day', '26'))
        end_day = int(ir_config_parameter.get_int('payroll.payslip_end_day', '25'))
        return start_day, end_day

    def _default_date_start(self):
        start_day, end_day = self._get_payslip_period_config()
        return fields.Date.to_string((date.today()-relativedelta(months=1)).replace(day=start_day))

    def _default_date_end(self):
        start_day, end_day = self._get_payslip_period_config()
        return fields.Date.to_string(date.today().replace(day=end_day))


    date_start = fields.Date(
        string='From', readonly=False, required=True,
        compute="_compute_date_start", store=True, precompute=True,
        default=lambda self: self._default_date_start())
    date_end = fields.Date(
        string='To', readonly=False, required=True,
        compute="_compute_date_end", store=True, precompute=True,
        default=lambda self: self._default_date_end())
    active = fields.Boolean("Active",default=True)

    @api.model_create_multi
    def create(self, vals_list):
        start_day, end_day = self._get_payslip_period_config()
        for vals in vals_list:
            if vals.get("date_start"):
                date_start = fields.Date.to_date(vals["date_start"]) - relativedelta(months=1)
                vals["date_start"] = date_start.replace(day=start_day)

            if vals.get("date_end"):
                date_end = fields.Date.to_date(vals["date_end"])
                vals["date_end"] = date_end.replace(day=end_day)
        return super().create(vals_list)
