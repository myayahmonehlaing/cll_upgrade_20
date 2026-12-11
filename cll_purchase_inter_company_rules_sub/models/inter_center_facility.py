# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from lxml import etree


class InterCenterFacility(models.Model):
    _name = 'inter.center.facility'
    _description ="""
    Set-up for Inter Company Sale Center
    """

    name = fields.Char(string="Name")
    center_id = fields.Many2one(comodel_name='sale.center', string="Sale Center")
    facility_id = fields.Many2one(comodel_name='res.facility', string="Facility")
    partner_id = fields.Many2one(comodel_name='res.partner', string="Partner")
    company_id = fields.Many2one(comodel_name='res.company', string="Company", required=True, default=lambda self: self.env.company)


    def copy(self, default=None):
        self.ensure_one()
        default = dict(default or {})
        if 'name' not in default:
            default['name'] = _("%s (copy)", self.name)
        return super(InterCenterFacility, self).copy(default=default)


    @api.model
    def get_views(self, views, options=None):
        res = super().get_views(views, options)
        for view_type, view_data in res.get('views', {}).items():
            if not view_data or not view_data.get('arch'):
                continue

            try:
                arch = view_data['arch']
                doc = etree.fromstring(arch)
                # Hide company_id
                if self.env.company.use_facility_code_to_determine_prefix:
                    for field in doc.xpath("//field[@name='facility_id']"):
                        field.set('required', '1')
                view_data['arch'] = etree.tostring(doc, encoding='unicode')

            except etree.XMLSyntaxError:
                continue

        return res
