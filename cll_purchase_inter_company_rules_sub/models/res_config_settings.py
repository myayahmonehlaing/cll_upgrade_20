# -*- coding: utf-8 -*-
from odoo import models, fields, api
from .res_company import new_rule_type


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    module_cll_purchase_inter_company_rules_sub = fields.Boolean(string="Manage Inter company Sub-con")
    auto_validation_sub = fields.Boolean(related='company_id.auto_validation_sub', readonly=False)
    sub_warehouse_id = fields.Many2one(
        related='company_id.sub_warehouse_id',
        string='Warehouse For Purchase Orders of sub-con',
        readonly=False,
        domain=lambda self: [('company_id', '=', self.env.company.id)])
    sub_intercompany_user_id = fields.Many2one(related='company_id.sub_intercompany_user_id', readonly=False, required=True)
    sub_rule_type = fields.Selection(related='company_id.sub_rule_type', readonly=False)

    @api.onchange('sub_rule_type')
    def onchange_rule_type(self):
        if self.sub_rule_type not in new_rule_type.keys():
            self.auto_validation_sub = False
            self.sub_warehouse_id = False
        elif self.sub_rule_type != self.env.company.sub_rule_type:
            warehouse_id = self.sub_warehouse_id or self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
            self.sub_warehouse_id = warehouse_id

    @api.depends('sub_rule_type', 'auto_validation_sub', 'sub_warehouse_id', 'company_id')
    def _compute_intercompany_transaction_message(self):
        super()._compute_intercompany_transaction_message()
        for record in self:
            if record.sub_rule_type == 'sub_purchase':
                record.intercompany_transaction_message = record.company_id._intercompany_transaction_message_subcon(
                    record.sub_rule_type, record.auto_validation_sub, record.sub_warehouse_id)
