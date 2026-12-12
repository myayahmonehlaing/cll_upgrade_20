# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models,api,Command, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    # def action_post(self):
    #     if self.env.context.get('active_model') and  self.env.context['active_model'] == 'hr.expense.sheet' and self.env.context['active_id']:
    #         self.env[self.env.context['active_model']].browse(self.env.context['active_id']).action_create_tracking_values()
    #     super().action_post()

    def _creation_message(self):
        self.expense_ids.mapped('sheet_id').action_create_tracking_values()
        return  super()._creation_message()