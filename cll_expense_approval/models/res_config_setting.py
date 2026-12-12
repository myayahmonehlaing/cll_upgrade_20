# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class Company(models.Model):
    _inherit = "res.company"

    expense_sheet_approval = fields.Boolean(string="Expense Report Approval")


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    expense_sheet_approval = fields.Boolean(
        related="company_id.expense_sheet_approval",
        string="Expense Report Approval",
        readonly=False,
    )
