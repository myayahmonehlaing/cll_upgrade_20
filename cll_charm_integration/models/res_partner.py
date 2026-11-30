# models/res_partner.py
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # CharmHealth Integration Fields
    charm_patient_id = fields.Char(
        string="Charm Patient ID",
        index=True,
        help="Original patient ID from CharmHealth",
    )

    charm_patient_record_id = fields.Char(
        string="Charm Patient Record ID", help="Patient record ID from CharmHealth"
    )

    # Partner type flags (from CSV import)
    is_patient = fields.Boolean(
        string="Is Patient",
        default=False,
        help="Indicates if this partner is a patient",
    )

    # Charm specific fields
    patient_dob = fields.Date(
        string="Patient Date of Birth", help="Date of birth from CharmHealth"
    )

    patient_record_id = fields.Char(
        string="Patient Record ID", help="Patient record identifier"
    )

    charm_sync_date = fields.Datetime(
        string="Charm Sync Date",
        help="Date when this partner was last synced with CharmHealth",
    )
