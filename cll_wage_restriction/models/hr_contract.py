from odoo import api, fields, models, _
from odoo.fields import Many2one


class Contract(models.Model):
    _inherit = 'hr.contract'
    _description = 'Contract'

    wage = fields.Monetary('Wage', required=True, tracking=False, exportable=False,help="Employee's monthly gross wage.",
                           group_operator="avg", copy=False, groups="cll_wage_restriction.group_contract_wage_permission")

    contract_wage = fields.Monetary('Contract Wage', compute='_compute_contract_wage', exportable=False)
    hourly_wage = fields.Monetary('Hourly Wage', tracking=True, help="Employee's hourly gross wage.", exportable=False)
    daily_allowance = fields.Monetary(string="Daily Allowance",groups="cll_wage_restriction.group_contract_wage_permission", exportable=False)
    profession_fee = fields.Monetary(string="Proficiency Fee",groups="cll_wage_restriction.group_contract_wage_permission", exportable=False)
    insurance_fees = fields.Monetary(string="Insurance Fees",groups="cll_wage_restriction.group_contract_wage_permission", exportable=False)
    wage_history_ids = fields.One2many('wage.history', 'contract_id', string="Wage History", exportable=False)
    insurance_fees_ids = fields.One2many('insurance.fees.history', 'contract_id', string="Insurance Fee History", exportable=False)
    daily_allowance_ids = fields.One2many('daily.allowance.history', 'contract_id', string="Daily Allowance History", exportable=False)
    profession_fee_ids = fields.One2many('profession.fee.history', 'contract_id', string="Profession Fee History", exportable=False)
    payslip_enabled = fields.Boolean(string ='Payslip Enabled')

    @classmethod
    def _get_exclude_list(cls):
        return ['contract_wage', 'hourly_wage','daily_allowance','profession_fee','insurance_fees']

    def export_data(self, fields_to_export):
        exclude_list = self._get_exclude_list()
        for field in exclude_list:
            if field in fields_to_export:
                fields_to_export.remove(field)
        return super(Contract, self).export_data(fields_to_export)

    def write(self, vals):
        for contract in self:
            contract.create_wage_history(vals)
            contract.create_insurance_fees_history(vals)
            contract.create_daily_allowance_history(vals)
            contract.create_profession_fee_history(vals)

        return super(Contract, self).write(vals)

    def create_wage_history(self,vals):
        if 'wage' in vals:
            original_wage = self.wage
            new_wage = vals.get('wage')
            # Create history log
            self.env['wage.history'].create({
                'name': f"Updated by {self.env.user.name}",
                'date': fields.Datetime.now(),
                'original_amount': original_wage,
                'amount': new_wage,
                'contract_id': self.id,
            })

    def create_insurance_fees_history(self, vals):
        if 'insurance_fees' in vals:
            original_insurance = self.insurance_fees
            new_insurance = vals.get('insurance_fees')
            # Create history log
            self.env['insurance.fees.history'].create({
                'name': f"Updated by {self.env.user.name}",
                'date': fields.Datetime.now(),
                'original_amount': original_insurance,
                'amount': new_insurance,
                'contract_id': self.id,
            })

    def create_daily_allowance_history(self,vals):
        if 'daily_allowance' in vals:
            original_allowance = self.daily_allowance
            new_allowance = vals.get('daily_allowance')
            # Create history log
            self.env['daily.allowance.history'].create({
                'name': f"Updated by {self.env.user.name}",
                'date': fields.Datetime.now(),
                'original_amount': original_allowance,
                'amount': new_allowance,
                'contract_id': self.id,
            })

    def create_profession_fee_history(self,vals):
        if 'profession_fee' in vals:
            original_profession = self.profession_fee
            new_profession = vals.get('profession_fee')
            # Create history log
            self.env['profession.fee.history'].create({
                'name': f"Updated by {self.env.user.name}",
                'date': fields.Datetime.now(),
                'original_amount': original_profession,
                'amount': new_profession,
                'contract_id': self.id,
            })


class wage_histroy(models.Model):
    _name = 'wage.history'
    _description = 'Wage History'


    name = fields.Char(string="Changed By")
    date = fields.Datetime(string="Date Changed")
    original_amount = fields.Float(string="Original Amount")
    amount = fields.Float(string="Updated Amount")
    contract_id = fields.Many2one('hr.contract', string="Contract")

class InsuranceFees(models.Model):
    _name = 'insurance.fees.history'
    _description = 'Insurance Fees History'


    name = fields.Char(string="Changed By")
    date = fields.Datetime(string="Date Changed")
    original_amount = fields.Float(string="Original Amount")
    amount = fields.Float(string="Updated Amount")
    contract_id = fields.Many2one('hr.contract', string="Insurance")

class DailyAllowance(models.Model):
    _name = 'daily.allowance.history'
    _description = 'Daily Allowance History'


    name = fields.Char(string="Changed By")
    date = fields.Datetime(string="Date Changed")
    original_amount = fields.Float(string="Original Amount")
    amount = fields.Float(string="Updated Amount")
    contract_id = fields.Many2one('hr.contract', string="Allowance")

class ProfessionFee(models.Model):
    _name = 'profession.fee.history'
    _description = 'Profession Fee History'


    name = fields.Char(string="Changed By")
    date = fields.Datetime(string="Date Changed")
    original_amount = fields.Float(string="Original Amount")
    amount = fields.Float(string="Updated Amount")
    contract_id = fields.Many2one('hr.contract', string="Profession")

