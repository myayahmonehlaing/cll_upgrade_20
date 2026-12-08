from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    health_claim_journal_id = fields.Many2one(
        "account.journal",
        string="Health Claim Journal",
        related="company_id.health_claim_journal_id",
        readonly=False,
    )
