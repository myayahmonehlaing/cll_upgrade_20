# controllers/webhook_controller.py
import json
import logging

from odoo import fields, http
from odoo.http import request

_logger = logging.getLogger(__name__)


class CharmWebhookController(http.Controller):

    @http.route(
        "/webhook/charm/invoice",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
    )
    def charm_invoice_webhook(self):
        """Receive and record all webhook calls from CharmHealth"""

        try:
            # 1. Capture all headers
            headers = dict(request.httprequest.headers)

            action_header = headers.get("X-Charm-Action")
            source_ip = request.httprequest.remote_addr

            # 2. Capture raw payload
            payload_raw = request.httprequest.data.decode("utf-8")
            payload_dict = json.loads(payload_raw) if payload_raw else {}

            # 3. CREATE DEBUG RECORD (synchronously - but this is fast)
            webhook_log = (
                request.env["charm.webhook.log"]
                .sudo()
                .create(
                    {
                        "action": action_header,
                        "invoice_id": payload_dict.get("invoice_id", ""),
                        "invoice_number": payload_dict.get("invoice_number", ""),
                        "patient_id": payload_dict.get("patient_id", ""),
                        "webhook_payload": payload_raw,
                        "raw_headers": json.dumps(headers, indent=2),
                        "source_ip": source_ip,
                        "state": "received",
                        "received_at": fields.Datetime.now(),
                        "response_status": 200,
                        "response_message": "Webhook recorded for async processing",
                    }
                )
            )

            # Enqueue job for async processing
            webhook_log._enqueue_webhook_job()

            return http.Response(
                json.dumps(
                    {
                        "status": "success",
                        "log_id": webhook_log.id,
                        "message": "Webhook enqueued for processing",
                    }
                ),
                status=200,
                content_type="application/json",
            )

        except json.JSONDecodeError as e:
            _logger.error("Invalid JSON payload: %s", str(e))
            return http.Response(
                json.dumps({"status": "error", "message": f"Invalid JSON: {str(e)}"}),
                status=200,
                content_type="application/json",
            )
