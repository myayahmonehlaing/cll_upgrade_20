from odoo import api, fields, models, _
from odoo.fields import Many2one


class Contract(models.Model):
    _inherit = 'hr.version'

    hourly_wage = fields.Float('Hourly Wage', digits=(16, 4), tracking=1, help="Employee's hourly gross wage.",
                               groups="hr_payroll.group_hr_payroll_user",exportable=False)
    daily_allowance = fields.Monetary(string="Daily Allowance",groups="cll_wage_restriction.group_contract_wage_permission", exportable=False)
    profession_fee = fields.Monetary(string="Proficiency Fee",groups="cll_wage_restriction.group_contract_wage_permission", exportable=False)
    insurance_fees = fields.Monetary(string="Insurance Fees",groups="cll_wage_restriction.group_contract_wage_permission", exportable=False)


    @classmethod
    def _get_exclude_list(cls):
        return ['wage','contract_wage', 'hourly_wage','daily_allowance','profession_fee','insurance_fees']

    def export_data(self, fields_to_export):
        exclude_list = self._get_exclude_list()
        for field in exclude_list:
            if field in fields_to_export:
                fields_to_export.remove(field)
        return super(Contract, self).export_data(fields_to_export)


