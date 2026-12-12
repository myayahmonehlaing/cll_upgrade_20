# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models

class PurchaseOrderLine(models.Model):
    _inherit = 'res.company'

    vendor_id = fields.Many2one("res.partner", "General Vendor")
    approval_warehouse_id = fields.Many2one("stock.warehouse", "Requisition Warehouse")

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    vendor_id = fields.Many2one("res.partner",related="company_id.vendor_id",readonly=False)
    approval_warehouse_id = fields.Many2one("stock.warehouse", related="company_id.approval_warehouse_id", readonly=False)