# -*- coding: utf-8 -*-
from odoo import api, fields, models, _, SUPERUSER_ID

new_rule_type = {
    'not_synchronize' : 'Do not synchronize',
    'sub_purchase': 'Synchronize Sub-con Purchase Order'
}

class res_company(models.Model):
    _inherit = 'res.company'

    auto_validation_sub = fields.Boolean(string="Automatic Validation")
    sub_rule_type = fields.Selection(selection=list(new_rule_type.items()), string="Sub-con Rule",
        help='Select the type to setup inter company rules in selected company.', default='not_synchronize')
    sub_warehouse_id = fields.Many2one("stock.warehouse", string="Sub-con Warehouse",
        help="Default value to set on Sales Orders that will be created based on Purchase Orders made to this company for sub-con")

    sub_intercompany_user_id = fields.Many2one("res.users", string="Sub-con Create as", default=SUPERUSER_ID, domain=["|", ["active", "=", True], ["id", "=", SUPERUSER_ID]],
        help="Responsible user for creation of documents triggered by intercompany rules for sub-con.")

    # def _intercompany_transaction_message_subcon(self, sub_rule_type, auto_validation_sub, warehouse_id):
    #     generated_object = {
    #         'sub_purchase': _('sales order'),
    #         False: ''
    #     }
    #     event_type = {
    #         'sub_purchase': _('purchase order'),
    #         False: ''
    #     }
    #     text = {
    #         'validation': _('validated') if auto_validation_sub else _('draft'),
    #         'generated_object': generated_object[sub_rule_type],
    #         'warehouse': warehouse_id.sudo().display_name,
    #         'event_type': event_type[sub_rule_type],
    #         'company': self.name,
    #     }
    #     return _(
    #         'Generate a %(validation)s %(generated_object)s using '
    #         'warehouse %(warehouse)s when a company confirms a '
    #         '%(event_type)s for %(company)s.', **text)
    #
    # @api.depends('sub_rule_type', 'auto_validation_sub', 'sub_warehouse_id', 'name')
    # def _compute_intercompany_transaction_message(self):
    #     super(res_company, self)._compute_intercompany_transaction_message()
    #     for record in self:
    #         if record.sub_rule_type== 'sub_purchase':
    #             record.intercompany_transaction_message = record._intercompany_transaction_message_subcon(record.sub_rule_type, record.auto_validation_sub, record.sub_warehouse_id)

    @api.onchange('sub_rule_type')
    def onchange_rule_type(self):
        if self.sub_rule_type not in new_rule_type.keys():
            self.auto_validation_sub = False
            self.sub_warehouse_id = False
        else:
            warehouse_id = self.env['stock.warehouse'].search([('company_id', '=', self._origin.id)], limit=1)
            self.sub_warehouse_id = warehouse_id
