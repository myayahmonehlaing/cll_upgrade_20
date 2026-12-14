from odoo import fields, models

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'
    
    payslip_date_from = fields.Datetime(
        string="Payslip Date From",
        config_parameter='cll_wage_restriction.payslip_date_from'
    )
