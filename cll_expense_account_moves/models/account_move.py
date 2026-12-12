from odoo import models, fields, api, _ 
from odoo.exceptions import UserError, ValidationError, AccessError, RedirectWarning
from odoo import Command


class AccountMove(models.Model):
    _inherit = 'account.move'

    intercompany_debit_note_id = fields.Many2one('intercompany.debit.note', string='Intercompany Debit Note', 
                                                 copy=False, readonly=True,)
    intercompany_source_invoice_id = fields.Many2one('account.move', string='Intercompany Debit Note (Inv)', copy=False, readonly=True,)
    intercompany_generated_bill_id = fields.Many2one('account.move', string='Intercompany Credit Note (Bill)', copy=False, readonly=True,)
    
    def action_post(self):
        result = super().action_post()

        for invoice in self:
            if (
                invoice.move_type == 'out_invoice'
                and invoice.intercompany_debit_note_id
            ):
                invoice._create_intercompany_vendor_bill()

        return result

    def _create_intercompany_vendor_bill(self):
        self.ensure_one()

        if self.intercompany_generated_bill_id:
            return self.intercompany_generated_bill_id

        source_invoice = self

        target_company = self.partner_id.inter_company_id
        if not target_company:
            raise UserError(
                _(
                    'Set Inter-Company for selected partner "%s".'
                ) % source_invoice.partner_id.display_name
            )
        
        if not target_company.intercompany_credit_journal_id:
            raise UserError(
                _(
                    'Please configure the Credit Note Journal '
                    'for company %s.'
                ) % target_company.display_name
            )

        vendor = source_invoice.company_id.partner_id

        target_env = self.env['account.move'].with_company(target_company)

        bill_vals = source_invoice._prepare_intercompany_bill_vals(
            target_company,
            vendor,
        )

        bill = target_env.create(bill_vals)

        source_invoice.write({
            'intercompany_generated_bill_id': bill.id,
        })

        bill.write({
            'intercompany_source_invoice_id': source_invoice.id,
        })

        source_invoice.message_post(
            body=_('Bill Created - %s') % bill.display_name,
            subtype_xmlid='mail.mt_note',
        )

        return bill

    def _prepare_intercompany_bill_vals(self, target_company, vendor,):
        self.ensure_one()

        attachments = self.move_attachment_ids
        attachments.write({'public': True})

        vals = {
            'ref': self.name,
            'move_type': 'in_invoice',
            'partner_id': vendor.id,
            'company_id': target_company.id,
            'journal_id': (
                target_company.intercompany_credit_journal_id.id
            ),
            'facility_id': False,
            'invoice_date': self.invoice_date,
            'date': self.date,
            'currency_id': self.currency_id.id,
            'intercompany_source_invoice_id': self.id,
            'move_attachment_ids': [
                Command.link(attachment.id)
                for attachment in attachments
            ],
            'invoice_line_ids': [
                (0, 0, self._prepare_intercompany_bill_line_vals(line))
                for line in self.invoice_line_ids
            ],
        }

        return vals

    def _prepare_intercompany_bill_line_vals(self, invoice_line):
        self.ensure_one()

        product = invoice_line.product_id

        account = self._get_bill_account_for_product(
            product
        )

        vals = {
            'product_id': product.id,
            'name': invoice_line.name,
            'quantity': invoice_line.quantity,
            'price_unit': invoice_line.price_unit,
            'account_id': account.id,
        }

        return vals

    def _get_bill_account_for_product(self, product):
        self.ensure_one()

        target_company = self.partner_id.inter_company_id
        if not target_company:
            raise UserError(
                _(
                    'Set Inter-Company for selected partner "%s".'
                ) % self.partner_id.display_name
            )
        
        product = product.with_company(target_company)

        account = (
            product.property_account_expense_id
            or product.categ_id.property_account_expense_categ_id
        )

        if not account:
            raise UserError(
                _(
                    'No expense account is configured for product "%s" '
                    'for company "%s".'
                ) % (
                    product.display_name,
                    target_company.display_name,
                )
            )

        return account

    def action_open_intercompany_debit_note_view(self):
        self.ensure_one()
        return {
            'name': _('Debit Note Form'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'res_model': 'intercompany.debit.note',
            'res_id': self.intercompany_debit_note_id.id
        }
    

class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    intercomp_db_line_amt = fields.Float(string="Intercompany Debit Note Line Amount", readonly=True, copy=False)

    @api.constrains('price_subtotal', 'price_total') 
    def _check_expense_amount_limit(self): 
        for record in self: 
            inter_db_line_subtotal = record.intercomp_db_line_amt
            if ( record.move_id.intercompany_debit_note_id and ((record.price_subtotal > inter_db_line_subtotal) or (record.price_total > inter_db_line_subtotal))): 
                raise ValidationError( _( 'The Invoice Lines amount cannot exceed ' 'the Line Amount of the related Debit Note.' ) )