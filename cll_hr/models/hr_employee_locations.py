from odoo import fields, models, _


class HrLocations(models.Model):
    _name = "hr.employee.locations"
    _inherits = {"res.partner": "partner_id"}

    partner_id = fields.Many2one(comodel_name="res.partner", string="Partner")
    radius = fields.Float(string="Zone Radius")
