# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError,ValidationError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def action_confirm(self):
        if any(move.approval_requisition_line_id for move in self.move_ids) and \
                not all(move.approval_requisition_line_id for move in self.move_ids):
            raise ValidationError(_("All stock moves must have an Approval Requisition Line."))
        return super().action_confirm()


class StockMove(models.Model):
    _inherit = 'stock.move'

    approval_requisition_line_id = fields.Many2one(
        'approval.requisition.line',
        string='Approval Requisition Line', copy=False)
