# wizards/charm_webhook_detail_wizard.py\

from odoo import fields, models


class CharmWebhookDetailWizard(models.TransientModel):
    _name = "charm.webhook.detail.wizard"
    _description = "Webhook Detail Viewer"

    webhook_log_id = fields.Many2one("charm.webhook.log", string="Webhook Log")
    payload = fields.Text(string="Raw Payload", readonly=True)
    headers = fields.Text(string="Raw Headers", readonly=True)
