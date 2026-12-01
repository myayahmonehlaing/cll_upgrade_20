# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _


class ResourceCalendar(models.Model):

    _inherit = "resource.calendar"

    hours_per_day = fields.Float(
        "Average Hour per Day",
        compute=None,
        digits=(2, 2),
        help="Average hours per day a resource is supposed to work with this calendar.",
    )
