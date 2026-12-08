"""Wizard to retry fetching ZKT attendances for a specific date."""

# pylint: disable=too-few-public-methods,import-error
from odoo import fields, models


class RetryZktRecord(models.TransientModel):
    """Wizard to retry fetching ZKT attendances for a specific date."""

    _name = "retry.zkt.wizard"
    _description = "Wizard to retry with target date ZKT attendances"

    target_date = fields.Date(
        string="Target Date",
        required=True,
        default=fields.Date.today,
    )

    def action_retry_fetch(self):
        """Retry fetching attendance for the specified date."""
        self.ensure_one()
        self.env["zkt.record"].fetch_and_sync_attendance(
            target_date=self.target_date.strftime("%Y-%m-%d")
        )
        return {"type": "ir.actions.act_window_close"}
