from odoo import models, fields, api, _ 
from odoo.exceptions import UserError, ValidationError, AccessError, RedirectWarning
from odoo import Command


class HrExpenseSheet(models.Model):
    _inherit = 'hr.expense.sheet'

    intercompany_debit_note_ids = fields.One2many('intercompany.debit.note', 'expense_sheet_id',
                                        string='Intercompany Debit Notes', readonly=True,)
    intercompany_debit_note_count = fields.Integer(string='Debit Note Count',
                                        compute='_compute_intercompany_debit_note_count',)
    can_create_debit_note = fields.Boolean(string='Can Create Debit Note',
                                        compute='_compute_can_create_debit_note',)

    def _compute_intercompany_debit_note_count(self):
        for sheet in self:
            sheet.intercompany_debit_note_count = len(
                sheet.intercompany_debit_note_ids
            )

    @api.depends('state', 'intercompany_debit_note_ids.state')
    def _compute_can_create_debit_note(self):
        for sheet in self:
            active_debit_notes = sheet.intercompany_debit_note_ids.filtered(
                lambda note: note.state != 'cancel'
            )

            sheet.can_create_debit_note = ( sheet.state == 'posted' and  not active_debit_notes )

    def action_create_debit_note(self): 
        self.ensure_one() 
        if self.state != 'posted': 
            raise UserError( _('A Debit Note can only be created from a Posted Expense Report.') ) 

        existing = self.env['intercompany.debit.note'].search([ 
             ('expense_sheet_id', '=', self.id), ('state', '!=', 'cancel'), ], limit=1) 

        if existing: 
            raise UserError( _('A Debit Note already exists for this Expense Report.') ) 

        if not self.company_id.intercompany_debit_journal_id: 
            raise UserError( _('Please configure the Debit Note Journal for the company.') ) 

        if not self.company_id.intercompany_credit_journal_id: 
            raise UserError( _('Please configure the Credit Note Journal for the company.') ) 
        
        debit_note = self.env['intercompany.debit.note'].create({ 
                                'expense_sheet_id': self.id, 
                                'exp_number': self.name, 
                                'company_id': self.company_id.id, 
                                'facility_id': self.facility_id.id, 
                                'invoice_date': self.date, 
                                'attachment_ids': [
                                                    Command.link(attachment.id)
                                                    for attachment in self.attachment_ids
                                                ],
                                'journal_id': self.company_id.intercompany_debit_journal_id.id, 
                                'currency_id': self.currency_id.id, 
                                # 'currency_rate': self.currency_rate, 
                                }) 
            
        return { 
            'type': 'ir.actions.act_window', 
            'res_model': 'intercompany.debit.note', 
            'res_id': debit_note.id, 
            'view_mode': 'form', 
            'target': 'current', 
            }

    def action_open_intercompany_debit_note_view(self):
        self.ensure_one()
        return { 
            'name': _('Debit Note Form'),
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'views': [[False, "list"], [False, "form"]],
            'res_model': 'intercompany.debit.note',
            'domain': [('id', 'in', self.intercompany_debit_note_ids.ids)],
        }
