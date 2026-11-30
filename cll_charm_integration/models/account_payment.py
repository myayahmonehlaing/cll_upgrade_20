# models/account_payment.py
from odoo import fields, models


class AccountPayment(models.Model):
    _inherit = "account.payment"

    # CharmHealth Integration Fields
    charm_webhook_log_id = fields.Many2one(
        "charm.webhook.log",
        string="Webhook Log",
        help="Reference to the webhook log that created this payment",
    )

    charm_payment_id = fields.Char(
        string="Charm Payment ID",
        index=True,
        help="Original payment ID from CharmHealth",
    )

    charm_transaction_id = fields.Char(
        string="Charm Transaction ID", help="Transaction ID from CharmHealth"
    )

    charm_receipt_number = fields.Char(
        string="Charm Receipt Number", help="Receipt number from CharmHealth"
    )

    charm_payment_method = fields.Char(
        string="Charm Payment Method",
        help="Payment method from CharmHealth (Cash, Check, etc.)",
    )

    is_charm_payment = fields.Boolean(
        string="Is Charm Payment",
        default=False,
        help="Indicates if this payment was created from CharmHealth",
    )
