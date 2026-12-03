# models/charm_webhook_retry.py
# pylint: disable= broad-exception-caught

import logging
from datetime import timedelta

from odoo import fields, models

_logger = logging.getLogger(__name__)


class CharmWebhookRetry(models.Model):
    _name = "charm.webhook.retry"
    _description = "Charm Webhook Daily Retry"

    def process_daily_retry(self):
        """
        Daily cron job to retry validation_failed records
        This runs once per day at 5 minutes past midnight
        """
        _logger.info("Starting daily retry cron for Charm webhooks")

        # Find all validation_failed records that need retry
        retry_records = self.env["charm.webhook.log"].search(
            [
                ("state", "=", "retry"),
                ("next_retry_at", "<=", fields.Datetime.now()),
                ("retry_count", "<", 3),  # Max 3 retries
            ]
        )

        count = 0
        for record in retry_records:
            _logger.info(
                "Retrying webhook %s - Invoice: %s", record.id, record.invoice_number
            )

            # Reset to received and retry
            record.write(
                {
                    "state": "received",
                    "retry_count": record.retry_count + 1,
                    "notes": f"Auto-retry attempt {record.retry_count + 1} by daily cron on {fields.Datetime.now()}",
                }
            )

            # Enqueue job for processing
            try:
                record._enqueue_webhook_job()
                count += 1
            except Exception as e:
                _logger.error("Failed to retry webhook %s: %s", record.id, str(e))
                record.write(
                    {
                        "state": "retry",
                        "error_message": f"Auto-retry failed: {str(e)}",
                        "notes": f"Auto-retry attempt {record.retry_count + 1} failed on {fields.Datetime.now()}",
                    }
                )

        _logger.info("Daily retry completed. Retried %s webhooks.", count)
        return True

    def cleanup_stale_jobs(self):
        """
        Cleanup webhook logs with stale job states
        """
        stale_records = self.env["charm.webhook.log"].search(
            [
                ("job_state", "=", "enqueued"),
                ("enqueued_at", "<=", fields.Datetime.now() - timedelta(hours=24)),
            ]
        )

        for record in stale_records:
            record.write(
                {
                    "job_state": "failed",
                    "notes": f"Job stale - enqueued at {record.enqueued_at} and not processed within 24 hours",
                }
            )
            _logger.warning("Stale job found for webhook %s", record.id)
