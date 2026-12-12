# -*- coding: utf-8 -*-

from odoo import models, api, _
from odoo.exceptions import ValidationError


class Warehouse(models.Model):
    _inherit = "stock.warehouse"

    @api.constrains('name')
    def _check_name(self):
        used_analytic_count=self.env['account.analytic.plan'].sudo().search_count(domain=[('warehouse_id', '=', self.id)])
        if used_analytic_count:
            raise ValidationError(_('%d Analytic Plans are used with this warehouse', used_analytic_count))
