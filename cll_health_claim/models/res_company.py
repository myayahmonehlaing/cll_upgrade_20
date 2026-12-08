from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    health_claim_journal_id = fields.Many2one(
        "account.journal",
        string="Health Claim Journal",
        domain="[('type', '=', 'purchase')]",
    )
