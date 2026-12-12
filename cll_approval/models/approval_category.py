# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class ApprovalCategory(models.Model):
    _inherit = 'approval.category'

    approval_type = fields.Selection(selection=[('requisition', 'Item Requisition')])
    follower_ids = fields.Many2many("res.partner",string="Followers")