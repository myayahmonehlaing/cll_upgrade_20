from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    claim_id = fields.Many2one(
        "health.claim",
        string="Health Claim",
        help="The health claim associated with this invoice.",
        ondelete="restrict",
        index=True,
    )
