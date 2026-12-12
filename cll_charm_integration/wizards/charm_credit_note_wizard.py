

import json
import logging
from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class CharmCreditNoteWizard(models.TransientModel):
    _name = 'charm.credit.note.wizard'
    _description = 'Import Credit Notes from CharmHealth'

    from_date = fields.Date(string='From Date', required=True)
    to_date = fields.Date(string='To Date', required=True)
    facility_id = fields.Char(string='Facility ID (Optional)')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('processing', 'Processing'),
        ('done', 'Done')
    ], default='draft')

    @api.model
    def _import_credit_notes(self, from_date, to_date, facility_id=None):
        """
        Core method to fetch and process Credit Notes.
        Can be called from wizard UI or from cron.
        Returns a dict with status and counts.
        """
        if not from_date or not to_date:
            raise UserError(_('Date range is required.'))

        # Prepare API parameters
        params = {
            'invoice_type': 'Credit Note',
            'date_name': 'invoice_date',
            'from_date': from_date.strftime('%Y-%m-%d'),
            'to_date': to_date.strftime('%Y-%m-%d'),
            'start_index': 1,
            'count': 100,
            'is_ascending': True,
        }
        if facility_id:
            params['facility_id'] = facility_id

        api_client = self.env['charm.api.client']
        processed_count = 0
        skipped_count = 0
        error_count = 0

        while True:
            try:
                response = api_client.get_invoices(params=params)
                if not response or response.get('code') != '0':
                    raise UserError(_('Failed to fetch Credit Notes: %s') % response.get('message', 'Unknown error'))
            except Exception as e:
                _logger.error(f"Credit Note import API error: {str(e)}")
                error_count += 1
                break

            invoices = response.get('invoices', [])
            if not invoices:
                break

            for invoice_data in invoices:
                try:
                    if self._process_credit_note(invoice_data):
                        processed_count += 1
                    else:
                        skipped_count += 1
                except Exception as e:
                    _logger.error(f"Error processing Credit Note {invoice_data.get('invoice_number')}: {str(e)}")
                    error_count += 1

            # Pagination
            if len(invoices) < params['count']:
                break
            params['start_index'] += params['count']

        return {
            'processed': processed_count,
            'skipped': skipped_count,
            'errors': error_count,
        }

    def action_import_credit_notes(self):
        """Manual wizard action."""
        self.ensure_one()
        self.state = 'processing'

        try:
            result = self._import_credit_notes(
                from_date=self.from_date,
                to_date=self.to_date,
                facility_id=self.facility_id
            )
            self.state = 'done'
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Import Completed'),
                    'message': _('Processed: %(processed)s, Skipped: %(skipped)s, Errors: %(errors)s') % result,
                    'type': 'success' if result['errors'] == 0 else 'warning',
                    'sticky': False,
                }
            }
        except Exception as e:
            self.state = 'draft'
            raise UserError(_('Error importing Credit Notes: %s') % str(e))

    @api.model
    def run_daily_credit_note_sync(self):
        """
        Cron method: automatically import Credit Notes for today.
        """
        today = fields.Date.today()
        result = self._import_credit_notes(
            from_date=today,
            to_date=today,
            facility_id=None  # Optionally you can make it configurable
        )
        _logger.info(
            "Daily Credit Note sync completed for %s: processed %(processed)s, skipped %(skipped)s, errors %(errors)s",
            today,
            result
        )
        return True

    def _process_credit_note(self, invoice_data):
        """
        Process a single Credit Note invoice.
        Returns True if processed, False if skipped (already exists).
        """
        invoice_id = invoice_data.get('invoice_id')
        invoice_number = invoice_data.get('invoice_number')

        # Avoid duplicates
        existing_log = self.env['charm.webhook.log'].search([
            ('invoice_id', '=', invoice_id),
            ('invoice_type', '=', 'Credit Note')
        ], limit=1)
        if existing_log:
            return False

        # Create webhook log entry
        log_vals = {
            'invoice_id': invoice_id,
            'invoice_number': invoice_number,
            'invoice_type': 'Credit Note',
            'action': 'Credit Note.Import',
            'state': 'received',
            'webhook_payload': json.dumps(invoice_data, indent=2),
            'full_invoice_response': json.dumps(invoice_data, indent=2),
            'received_at': fields.Datetime.now(),
        }

        # Link facility and company
        facility_code = invoice_data.get('facility_details', {}).get('facility_code')
        if facility_code:
            facility = self.env['res.facility'].sudo().search([('code', '=', facility_code)], limit=1)
            if facility:
                log_vals['facility_id'] = facility.id
                log_vals['company_id'] = facility.company_id.id

        webhook_log = self.env['charm.webhook.log'].sudo().create(log_vals)

        # Process using the existing webhook processor
        processor = self.env['charm.webhook.processor'].sudo()
        processor.process_webhook_log(webhook_log.id)

        return True
