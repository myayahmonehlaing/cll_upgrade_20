# models/sale_order.py
from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    # CharmHealth Integration Fields
    charm_invoice_id = fields.Char(
        string="Charm Invoice ID",
        index=True,
        help="Original invoice ID from CharmHealth",
    )

    charm_invoice_number = fields.Char(
        string="Charm Invoice Number",
        index=True,
        help="Invoice number from CharmHealth",
    )

    charm_invoice_type = fields.Char(
        string='Charm Invoice Type',
        help='Invoice or Credit Note from CharmHealth'
    )

    charm_webhook_log_id = fields.Many2one(
        "charm.webhook.log",
        string="Webhook Log",
        help="Reference to the webhook log that created this order",
    )

    # Methods
    def action_view_webhook_log(self):
        """View related webhook log"""
        self.ensure_one()
        return {
            "name": "Webhook Log",
            "type": "ir.actions.act_window",
            "res_model": "charm.webhook.log",
            "res_id": self.charm_webhook_log_id.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_sync_to_charm(self):
        """Manually sync order to CharmHealth"""
        # Implementation for manual sync
        return self.env["charm.api.client"].sync_order_to_charm(self)
