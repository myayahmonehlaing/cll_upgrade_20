# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, models, SUPERUSER_ID


class ResPartner(models.Model):
    _inherit = "res.partner"

    def write(self, vals):
        res = super(ResPartner, self).write(vals)

        if "partner_longitude" in vals or "partner_latitude" in vals:
            for partner in self:
                if partner.partner_longitude or partner.partner_latitude:
                    # Update hr.work.location records related to this partner
                    work_locations = (
                        self.env["hr.work.location"]
                        .with_user(SUPERUSER_ID)
                        .search([("address_id", "=", partner.id)])
                    )
                    for work_location in work_locations:
                        if "partner_longitude" in vals:
                            work_location.with_user(SUPERUSER_ID).write(
                                {"partner_longitude": vals["partner_longitude"]}
                            )
                        if "partner_latitude" in vals:
                            work_location.with_user(SUPERUSER_ID).write(
                                {"partner_latitude": vals["partner_latitude"]}
                            )

        return res
