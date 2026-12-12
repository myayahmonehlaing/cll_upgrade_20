from odoo import fields, models


class HrExpense(models.Model):
    _inherit = 'hr.expense'

    visiting_professional_id = fields.Many2one(
        'hr.visiting.professional',
        string='Visiting Professional',
        ondelete='restrict', tracking=True
    )