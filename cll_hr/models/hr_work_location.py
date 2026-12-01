# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class WorkLocation(models.Model):
    _inherit = "hr.work.location"

    radius = fields.Float(string="Radius")
    partner_latitude = fields.Float(
        string="Latitude", related="address_id.partner_latitude", store=True
    )
    partner_longitude = fields.Float(
        string="Longitude", related="address_id.partner_longitude", store=True
    )
