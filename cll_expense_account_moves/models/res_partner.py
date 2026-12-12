from odoo import models, fields, api, _ 


class ResPartner(models.Model):
    _inherit = 'res.partner'

    use_intercompany = fields.Boolean(string="Use Inter-Company")
    inter_company_id = fields.Many2one('res.company', string='Inter-Company', copy=False, readonly=False,)