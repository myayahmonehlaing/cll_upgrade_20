#  -*- coding: utf-8 -*-
#  Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

class AccountAnalyticPlan(models.Model):
    _inherit = 'account.analytic.plan'

    warehouse_id = fields.Many2one(comodel_name='stock.warehouse', ondelete='restrict')
    company_id = fields.Many2one('res.company', string='Company',readonly=False, default=lambda self: self.env.company)

    @api.constrains('name','warehouse_id')
    def _check_name(self):
        for record in self:
            if record.warehouse_id and record.name != record.warehouse_id.name:
                raise ValidationError(_("Plan name must be the same with related warehouse's name"))
