from odoo import fields, models


class ResFacility(models.Model):
    _inherit = "res.facility"

    is_sync = fields.Boolean(
        string="Sync from Charm",
        default=False,
        help="Indicates if this facility was synced from CharmHealth",
    )

    charm_facility_id = fields.Char(
        string="Charm Facility ID", help="Original facility ID from CharmHealth"
    )
