# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models

class Company(models.Model):
    _inherit = 'res.company'

    intercompany_debit_journal_id = fields.Many2one('account.journal', string='Debit Journal')
    intercompany_credit_journal_id = fields.Many2one('account.journal', string='Credit Journal')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    intercompany_debit_journal_id = fields.Many2one('account.journal', related='company_id.intercompany_debit_journal_id',
                                                      string='Debit Journal', readonly=False)
    intercompany_credit_journal_id = fields.Many2one('account.journal', related='company_id.intercompany_credit_journal_id',
                                                       string='Credit Journal', readonly=False)




