# models/charm_webhook_log.py
# pylint: disable= broad-exception-caught
import json
import logging
import traceback
from datetime import datetime, timedelta

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class CharmWebhookLog(models.Model):
    _name = "charm.webhook.log"
    _description = "CharmHealth Webhook Log"
    _order = "id desc"
    _rec_name = "display_name"
    _check_company_auto = True  # Enable multi-company

    # Company for multi-company filtering
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        help="Company for multi-company filtering",
    )

    # Facility for multi-company rule
    facility_id = fields.Many2one(
        "res.facility", string="Facility", help="Facility for multi-company filtering"
    )

    # Basic Information
    display_name = fields.Char(
        string="Display Name", compute="_compute_display_name", store=True
    )

    # Webhook Identification
    webhook_id = fields.Char(
        string="Webhook ID", help="Unique ID from Charm if provided"
    )

    # Action / Event Type
    action = fields.Char(
        string="Action",
        required=True,
        index=True,
        help="x-charm-action header value (Invoice.Add, Invoice.Paid, etc.)",
    )

    # Invoice Information
    invoice_id = fields.Char(
        string="Charm Invoice ID", index=True, help="invoice_id from payload"
    )

    invoice_number = fields.Char(
        string="Invoice Number", index=True, help="invoice_number from payload"
    )

    # Add this field
    invoice_type = fields.Char(
        string='Invoice Type',
        help='Invoice or Credit Note',
        index=True,
        default='Invoice'
    )

    patient_id = fields.Char(
        string="Patient ID", index=True, help="patient_id from payload"
    )

    # Store ALL response data
    full_invoice_response = fields.Text(
        string="Full Invoice Response",
        help="Complete invoice data from CharmHealth API",
    )

    # Payload Data
    raw_payload = fields.Text(
        string="Raw Payload", help="Complete raw JSON payload received"
    )

    webhook_payload = fields.Text(string="Webhook Payload")

    raw_headers = fields.Text(
        string="Raw Headers", help="Complete HTTP headers received"
    )

    # Processing Status
    state = fields.Selection(
        [
            ("received", "Received"),
            ("fetching", "Fetching Full Invoice"),
            ("validating", "Validating Data"),
            ("validation_failed", "Validation Failed"),
            ("processing", "Processing"),
            ("success", "Success"),
            ("failed", "Failed"),
            ("retry", "Retry Scheduled"),
            ("skipped", "Skipped (Duplicate)"),
        ],
        string="Status",
        default="received",
        index=True,
    )

    # Job Tracking
    job_uuid = fields.Char(string="Job UUID", help="Queue job UUID for tracking")
    job_state = fields.Selection(
        [
            ("pending", "Pending"),
            ("enqueued", "Enqueued"),
            ("started", "Started"),
            ("done", "Done"),
            ("failed", "Failed"),
        ],
        string="Job State",
        default="pending",
    )

    # Validation Results
    validation_errors = fields.Text(
        string="Validation Errors",
        help="Line-by-line validation errors from import validation",
    )
    error_summary = fields.Text(
        string="Error Summary", help="Summary of validation errors for quick review"
    )

    # Error Tracking
    error_message = fields.Text(
        string="Error Message", help="Error message if processing failed"
    )

    error_traceback = fields.Text(
        string="Error Traceback", help="Full error traceback for debugging"
    )

    # Retry Mechanism
    retry_count = fields.Integer(
        string="Retry Count", default=0, help="Number of retry attempts made"
    )

    max_retry = fields.Integer(
        string="Max Retry", default=3, help="Maximum number of retry attempts"
    )

    next_retry_at = fields.Datetime(
        string="Next Retry At", help="Scheduled time for next retry"
    )

    last_retry_at = fields.Datetime(
        string="Last Retry At", help="Time of last retry attempt"
    )

    # Processing Results
    odoo_model = fields.Char(
        string="Model Name",
        help="Name of the model associated with this log entry created/updated",
    )

    odoo_record_id = fields.Many2oneReference(
        model_field="odoo_model",
        string="Record ID",
        help="ID of created/updated record in Odoo",
    )

    odoo_record_name = fields.Char(
        string="Odoo Record Name", help="Name/Reference of created/updated record"
    )

    # Odoo References
    sale_order_id = fields.Many2one("sale.order", string="Sale Order")
    sale_order_name = fields.Char(
        string="Sale Order Name", related="sale_order_id.name"
    )

    account_payment_ids = fields.One2many(
        "account.payment", "charm_webhook_log_id", string="Payments Created"
    )

    # Payment Tracking
    payment_ids = fields.Text(string="Payment IDs")
    total_payment_amount = fields.Float(
        string="Total Payment Amount", compute="_compute_payment_totals"
    )

    # Response Tracking
    response_status = fields.Integer(
        string="Response Status", help="HTTP status code returned to Charm"
    )

    response_message = fields.Text(
        string="Response Message", help="Response message sent back to Charm"
    )

    # Timing
    received_at = fields.Datetime(
        string="Received At", default=fields.Datetime.now, required=True, index=True
    )

    processed_at = fields.Datetime(
        string="Processed At", help="Time when processing completed"
    )

    validated_at = fields.Datetime(string="Validated At")

    full_invoice_fetched_at = fields.Datetime(string="Full Invoice Fetched At")

    enqueued_at = fields.Datetime(string="Enqueued At")
    job_started_at = fields.Datetime(string="Job Started At")
    job_completed_at = fields.Datetime(string="Job Completed At")

    # Source Information
    source_ip = fields.Char(
        string="Source IP", help="IP address from which webhook was received"
    )

    # Notes
    notes = fields.Text(string="Notes", help="Additional notes or debug information")

    @api.depends("account_payment_ids.amount")
    def _compute_payment_totals(self):
        for record in self:
            record.total_payment_amount = sum(
                record.account_payment_ids.mapped("amount")
            )

    @api.depends("action", "invoice_number", "state")
    def _compute_display_name(self):
        for record in self:
            record.display_name = f"[{record.action}] {record.invoice_number or 'No Invoice'} - {record.state}"

    def get_parsed_full_response(self):
        """Return parsed JSON of full invoice response"""
        if not self.full_invoice_response:
            return {}
        try:
            return json.loads(self.full_invoice_response)
        except (RuntimeError, json.JSONDecodeError) as e:
            _logger.error("Error parsing full invoice response: {%s}", str(e))
            return {}

    def action_view_sale_order(self):
        """Open linked sale order"""
        return {
            "name": "Sale Order",
            "type": "ir.actions.act_window",
            "res_model": "sale.order",
            "res_id": self.sale_order_id.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_view_payments(self):
        """Open linked payments"""
        return {
            "name": "Payments",
            "type": "ir.actions.act_window",
            "res_model": "account.payment",
            "domain": [("id", "in", self.account_payment_ids.ids)],
            "view_mode": "tree,form",
            "target": "current",
        }

    def action_retry(self):
        """Manually retry failed webhook"""
        for record in self:
            # if record.state in ["validation_failed", "failed", "retry"]:
            record.write(
                {
                    "state": "received",
                    "retry_count": record.retry_count + 1,
                    "error_message": False,
                    "error_traceback": False,
                    "next_retry_at": False,
                    "job_uuid": False,
                    "job_state": "pending",
                    "notes": f"Manually retried by {self.env.user.name} on {fields.Datetime.now()}",
                }
            )
            # Enqueue job
            record._enqueue_webhook_job()

    def action_view_details(self):
        """View detailed payload and headers"""
        return {
            "name": f"Webhook Details - {self.display_name}",
            "type": "ir.actions.act_window",
            "res_model": "charm.webhook.detail.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_webhook_log_id": self.id,
                "default_payload": self.raw_payload,
                "default_headers": self.raw_headers,
            },
        }

    def action_mark_skipped(self):
        """Mark as skipped (duplicate)"""
        for record in self:
            record.write(
                {
                    "state": "skipped",
                    "notes": "Duplicate invoice - already processed from previous webhook or API poll",
                }
            )

    def action_validate_manually(self):
        """Manually validate after fixing errors"""
        for record in self:
            if record.state == "validation_failed":
                # Clear validation errors and retry
                record.write(
                    {
                        "state": "received",
                        "validation_errors": False,
                        "error_summary": False,
                        "job_uuid": False,
                        "job_state": "pending",
                        "notes": f"Manual validation reset by {self.env.user.name} on {fields.Datetime.now()}",
                    }
                )
                record._enqueue_webhook_job()

    def _enqueue_webhook_job(self):
        """Enqueue webhook processing job using queue_job"""
        for record in self:
            # Create job description
            description = (
                f"Process Charm Webhook - {record.invoice_number} ({record.action})"
            )

            # Enqueue job with delay option
            delayed_job = self.with_delay(priority=3, description=description).process_webhook_job(record.id)
            # delayed_job = self.process_webhook_job(record.id)
            # if delayed_job:
                # Fallback for older queue_job versions
                # record.write(
                #     {"job_state": "enqueued", "enqueued_at": fields.Datetime.now()}
                # )

            # Store job UUID
            if hasattr(delayed_job, "uuid"):
                record.write(
                    {
                        "job_uuid": delayed_job.uuid,
                        "job_state": "enqueued",
                        "enqueued_at": fields.Datetime.now(),
                    }
                )

            _logger.debug("Enqueued webhook job for {%s}", record.invoice_number)

    @api.model
    def process_webhook_job(self, webhook_log_id):
        """Queue job method to process webhook"""
        webhook_log = self.browse(webhook_log_id)

        if not webhook_log.exists():
            _logger.error("Webhook log %s not found", webhook_log_id)
            return

        # Update job state
        webhook_log.write(
            {"job_state": "started", "job_started_at": fields.Datetime.now()}
        )

        try:
            # Process the webhook
            processor = self.env["charm.webhook.processor"].sudo()
            result = processor.process_webhook_log(webhook_log_id)

            if result:
                webhook_log.write(
                    {"job_state": "done", "job_completed_at": fields.Datetime.now()}
                )
            else:
                webhook_log.write(
                    {"job_state": "failed", "job_completed_at": fields.Datetime.now()}
                )

        except Exception as e:
            _logger.error("Job failed for webhook {%s}: {%s}", webhook_log_id, str(e))
            webhook_log.write(
                {
                    "job_state": "failed",
                    "job_completed_at": fields.Datetime.now(),
                    "error_message": str(e),
                    "error_traceback": self._get_traceback(),
                }
            )

    def _schedule_daily_retry(self):
        """Schedule daily retry for failed validation"""
        if self.retry_count < self.max_retry:
            tomorrow = datetime.now() + timedelta(days=1)
            next_retry = tomorrow.replace(hour=0, minute=5, second=0)

            self.write(
                {
                    "state": "retry",
                    "next_retry_at": next_retry,
                    "notes": f"Daily retry scheduled at {next_retry} (attempt {self.retry_count + 1}/{self.max_retry})",
                }
            )
            _logger.debug(
                "Daily retry scheduled for webhook %s at %s", self.id, next_retry
            )
        else:
            self.write(
                {
                    "state": "failed",
                    "notes": f"Max retries ({self.max_retry}) exceeded. Manual intervention required.",
                }
            )
            _logger.error(
                "Webhook %s failed after %s attempts", self.id, self.retry_count
            )

    # Add to charm_webhook_log.py
    def cleanup_old_logs(self):
        """Delete logs older than 30 days"""
        cutoff_date = fields.Datetime.now() - timedelta(days=30)
        old_logs = self.search(
            [("received_at", "<", cutoff_date), ("state", "in", ["success", "skipped"])]
        )
        old_logs.unlink()
        _logger.debug("Cleaned up %s old webhook logs", len(old_logs))

    @api.model
    def _get_traceback(self):
        return traceback.format_exc()
