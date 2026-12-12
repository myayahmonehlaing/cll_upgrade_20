# -*- coding: utf-8 -*-

from xlrd import sheet

from odoo import fields, models, api, Command, _ 
from datetime import datetime
from odoo.exceptions import UserError, ValidationError, AccessError, RedirectWarning
from collections import defaultdict



class IntercompanyDebitNote(models.Model):
    _name = 'intercompany.debit.note'
    _rec = 'name'
    _inherit = ['mail.thread'] 
    _description = "Intercompany Debit Note"

    expense_sheet_id = fields.Many2one('hr.expense.sheet', copy=False)
    name = fields.Char('Name Code', required=True, copy=False, default='New')
    facility_id = fields.Many2one('res.facility', 'Facility')
    invoice_date = fields.Date(string='Invoice Date')  
    exp_number = fields.Char(string='EXP Number')
    journal_id = fields.Many2one('account.journal', string='Journal', readonly=False, store=True,
                                 company_dependent=True, default=lambda self: self.env.company.intercompany_debit_journal_id)
    company_currency_id = fields.Many2one(
            string='Company Currency',
            related='company_id.currency_id', readonly=True,
        )
    currency_id = fields.Many2one(
            "res.currency",
            string="Currency",
            default=lambda self: self.env.company.currency_id,
        )
    expense_total_amt = fields.Float(string="Expense Total Amount", digits='Product Price')
    attachment_ids = fields.Many2many('ir.attachment', string="Attachment")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    debit_note_line = fields.One2many('intercompany.debit.note.line', 'debit_note_id', 'Debit Note Line', copy=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('cancel', 'Cancelled')
    ], string='Status', readonly=True, index=True, copy=False, default='draft', tracking=True)
    total_db_amount= fields.Monetary(string="Total", currency_field='currency_id', compute='_compute_total_db_amount', store=True)
    invoice_ids = fields.One2many('account.move', 'intercompany_debit_note_id',
                                  string='Customer Invoices', readonly=True,)
    invoice_count = fields.Integer(string='Invoice Count', compute='_compute_invoice_count',)
    currency_rate = fields.Float(compute='_compute_currency_rate',
                                 help="Currency rate from company currency to document currency.",store=True, readonly=False,)
    is_multiple_currency = fields.Boolean(string="Is currency_id different from the company_currency_id",
                                          compute='_compute_is_multiple_currency',)

    @api.depends('currency_id')
    def _compute_currency_rate(self):
        for record in self:
            if record.currency_id :
                record.currency_rate = 1 / self.env['res.currency']._get_conversion_rate(
                    from_currency=record.company_currency_id,
                    to_currency=record.currency_id,
                    company=record.company_id,
                    date=record._get_rate_date(),
                )
            else:
                record.currency_rate = 1

    def _get_rate_date(self):
        self.ensure_one()
        return self.invoice_date or fields.Date.context_today(self)

    @api.depends('currency_id', 'company_id.currency_id')
    def _compute_is_multiple_currency(self):
        for rec in self:
            rec.is_multiple_currency = rec.currency_id != rec.company_currency_id
            
    def _compute_invoice_count(self):
        for rec in self:
            rec.invoice_count = len(rec.invoice_ids)

    @api.depends('debit_note_line.total_amt')
    def _compute_total_db_amount(self):
        for debitn in self:
            total = sum(line.total_amt for line in debitn.debit_note_line)
            debitn.total_db_amount = total 

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code(
                        'intercompany.debit.note'
                    ) or 'New'
        result = super().create(vals_list)
        if result.name and result.facility_id:
            result.name = result.facility_id.code + '/' + result.name
        return result

    def action_confirm(self):
        for record in self:
            record._validate_before_confirm()

            invoices = record._create_customer_invoices()

            record.write({
                'state': 'confirm',
            })

        return True

    def _validate_before_confirm(self):
        self.ensure_one()

        if self.state != 'draft':
            raise UserError(
                _('Only Draft Debit Notes can be confirmed.')
            )

        if not self.debit_note_line:
            raise UserError(
                _('Please add at least one Debit Note line.')
            )

        if any(not line.partner_id for line in self.debit_note_line):
            raise UserError(
                _('Every Debit Note line must have a Partner.')
            )

        if not self.journal_id:
            raise UserError(
                _('Please select a Journal.')
            )

        if not self.currency_id:
            raise UserError(
                _('Please select a Currency.')
            )

    def _group_lines_by_partner(self):
        self.ensure_one()

        grouped_lines = defaultdict(
            lambda: self.env['intercompany.debit.note.line']
        )

        for line in self.debit_note_line:
            grouped_lines[line.partner_id] |= line

        return grouped_lines

    def _create_customer_invoices(self):
        self.ensure_one()

        grouped_lines = self._group_lines_by_partner()

        invoices = self.env['account.move']

        for partner, lines in grouped_lines.items():

            invoice_vals = self._prepare_invoice_vals(
                partner,
                lines,
            )

            # invoice_vals.pop('name', None)

            invoice = self.env['account.move'].create(
                invoice_vals
            )

            invoices |= invoice

        return invoices

    def _prepare_invoice_vals(self, partner, lines):
        self.ensure_one()

        vals = {
            'move_type': 'out_invoice',
            'partner_id': partner.id,
            'company_id': self.company_id.id,
            'invoice_date': self.invoice_date,
            'journal_id': self.journal_id.id,
            'currency_id': self.currency_id.id,
            'intercompany_debit_note_id': self.id,
            'move_attachment_ids': [
                Command.link(attachment.id)
                for attachment in self.attachment_ids
            ],
            'invoice_line_ids': [
                (0, 0, self._prepare_invoice_line_vals(line))
                for line in lines
            ],
        }

        if self.facility_id:
            vals['facility_id'] = self.facility_id.id

        if 'currency_rate' in self.env['account.move']._fields:
            vals['currency_rate'] = self.currency_rate

        return vals

    def _prepare_invoice_line_vals(self, line):
        return {
            'product_id': line.product_id.id,
            'name': (
                line.name
                or line.product_id.display_name
            ),
            'quantity': line.quantity,
            'price_unit': line.price,
            'intercomp_db_line_amt': line.total_amt,
            'account_id': line.account_id.id,
        }
        
    def action_cancel(self):
        for record in self: 
            restricted_invoices = record.invoice_ids.filtered(lambda inv: inv.state != 'cancel')
            if restricted_invoices:
                raise UserError(_('You cannot cancel this Debit Note because it has the related invoices that not in cancel. Please cancel all related invoices first.'))
        self.write({'state': 'cancel'})

    def action_open_expense_report(self):
        self.ensure_one()
        return {
            'name': self.expense_sheet_id.name,
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'res_model': 'hr.expense.sheet',
            'res_id': self.expense_sheet_id.id
        }

    def action_open_invoices_view(self):
        self.ensure_one()
        return { 
            'name': _('Invoices'),
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'views': [[False, "list"], [False, "form"]],
            'res_model': 'account.move',
            'domain': [('id', 'in', self.invoice_ids.ids)],
        }

    @api.constrains('total_db_amount') 
    def _check_expense_amount_limit(self): 
        for record in self: 
            if ( record.expense_sheet_id and record.total_db_amount > record.expense_sheet_id.total_amount ): 
                raise ValidationError( _( 'The Debit Note amount cannot exceed ' 'the Total Amount of the related Expense Report.' ) )

    
class IntercompanyDebitNoteLine(models.Model):
    _name = 'intercompany.debit.note.line'
    _inherit = ['analytic.mixin'] 
    _description = "Debit Note Lines"

    debit_note_id = fields.Many2one('intercompany.debit.note', string="Debit Note", required=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', string="Partner", index=True)
    product_id = fields.Many2one('product.product', string="Product", index=True, required=True)
    name = fields.Text(string="Label")
    account_id = fields.Many2one('account.account', string="Account", compute="_compute_account_id", store=True, readonly=False)
    quantity = fields.Float(string="Qty")
    product_uom_id = fields.Many2one('uom.uom', string='UOM', readonly=True) 
    currency_id = fields.Many2one('res.currency', related='debit_note_id.currency_id', string='Currency')
    price = fields.Float(string="Price")
    total_amt= fields.Monetary(string="Total", currency_field='currency_id', compute='_compute_total_amt', store=True)
    currency_rate = fields.Float(compute='_compute_currency_rate',
                                 help="Currency rate from company currency to document currency.", )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    @api.depends('currency_id', 'company_id', 'debit_note_id.invoice_date','debit_note_id.currency_rate')
    def _compute_currency_rate(self):
        for line in self:
            if line.currency_id :
                default_rate = self.env['res.currency']._get_conversion_rate(
                    from_currency=line.company_currency_id,
                    to_currency=line.currency_id,
                    company=line.company_id,
                    date=line._get_rate_date(),
                )
                line.currency_rate = ( 1 /  line.debit_note_id.currency_rate )  if not line.expense_sheet_id else default_rate
            else:
                line.currency_rate = 1
                
    @api.depends('quantity', 'price')
    def _compute_total_amt(self):
        for line in self:
            total = line.price * line.quantity
            line.total_amt = total 

    @api.depends("product_id")
    def _compute_account_id(self):
        for line in self:
            if line.product_id.property_account_expense_id:
                line.account_id = line.product_id.property_account_expense_id
            else:
                line.account_id = line.product_id.categ_id.property_account_expense_categ_id

    
    