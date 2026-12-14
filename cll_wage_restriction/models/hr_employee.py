from odoo import api, fields, models, _


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    wage = fields.Monetary(readonly=False, related="version_id.wage", inherited=True,exportable=False,
                           groups="cll_wage_restriction.group_contract_wage_permission",tracking=False)

    hourly_wage = fields.Float(string='Hourly Wage',related='version_id.hourly_wage', tracking=False, help="Employee's hourly gross wage.", exportable=False)
    daily_allowance = fields.Monetary(string="Daily Allowance",related='version_id.daily_allowance', groups="cll_wage_restriction.group_contract_wage_permission",
                                      inherited=True, tracking=False, exportable=False,readonly=False,)
    profession_fee = fields.Monetary(string="Proficiency Fee", related='version_id.profession_fee', groups="cll_wage_restriction.group_contract_wage_permission",
                                     inherited=True, tracking=False, exportable=False,readonly=False,)
    insurance_fees = fields.Monetary(string="Insurance Fees", related='version_id.insurance_fees', groups="cll_wage_restriction.group_contract_wage_permission",
                                     inherited=True, tracking=False, exportable=False,readonly=False,)
    payslip_enabled = fields.Boolean(string='Payslip Enabled')

    wage_history_ids = fields.One2many('wage.history', 'employee_id', string="Wage History", exportable=False)
    insurance_fees_ids = fields.One2many('insurance.fees.history', 'employee_id', string="Insurance Fee History", exportable=False)
    daily_allowance_ids = fields.One2many('daily.allowance.history', 'employee_id', string="Daily Allowance History", exportable=False)
    profession_fee_ids = fields.One2many('profession.fee.history', 'employee_id', string="Profession Fee History", exportable=False)

    @classmethod
    def _get_exclude_list(cls):
        return ['wage','contract_wage', 'hourly_wage','daily_allowance','profession_fee','insurance_fees']

    def export_data(self, fields_to_export):
        exclude_list = self._get_exclude_list()
        for field in exclude_list:
            if field in fields_to_export:
                fields_to_export.remove(field)
        return super(HrEmployee, self).export_data(fields_to_export)

    def write(self, vals):
        for employee in self:
            employee._create_history(vals)
        return super().write(vals)

    def _create_history(self, vals):
        history_map = {
            'wage': 'wage.history',
            'insurance_fees': 'insurance.fees.history',
            'daily_allowance': 'daily.allowance.history',
            'profession_fee': 'profession.fee.history',
        }
        for field, model in history_map.items():
            if field in vals:
                self.env[model].create({
                    'name': f"Updated by {self.env.user.name}",
                    'date': fields.Datetime.now(),
                    'original_amount': self[field],
                    'amount': vals[field],
                    'employee_id': self.id,
                })

class wage_histroy(models.Model):
    _name = 'wage.history'
    _description = 'Wage History'

    name = fields.Char(string="Changed By")
    date = fields.Datetime(string="Date Changed")
    original_amount = fields.Float(string="Original Amount")
    amount = fields.Float(string="Updated Amount")
    employee_id = fields.Many2one('hr.employee', string="Employee")

class InsuranceFees(models.Model):
    _name = 'insurance.fees.history'
    _description = 'Insurance Fees History'

    name = fields.Char(string="Changed By")
    date = fields.Datetime(string="Date Changed")
    original_amount = fields.Float(string="Original Amount")
    amount = fields.Float(string="Updated Amount")
    employee_id = fields.Many2one('hr.employee', string="Employee")

class DailyAllowance(models.Model):
    _name = 'daily.allowance.history'
    _description = 'Daily Allowance History'

    name = fields.Char(string="Changed By")
    date = fields.Datetime(string="Date Changed")
    original_amount = fields.Float(string="Original Amount")
    amount = fields.Float(string="Updated Amount")
    employee_id = fields.Many2one('hr.employee', string="Employee")

class ProfessionFee(models.Model):
    _name = 'profession.fee.history'
    _description = 'Profession Fee History'

    name = fields.Char(string="Changed By")
    date = fields.Datetime(string="Date Changed")
    original_amount = fields.Float(string="Original Amount")
    amount = fields.Float(string="Updated Amount")
    employee_id = fields.Many2one('hr.employee', string="Employee")


class EmployeesPublic(models.Model):
    _inherit = "hr.employee.public"
