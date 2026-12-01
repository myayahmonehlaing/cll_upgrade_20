from odoo import models, fields, api
from lxml import etree


class PlanningSlot(models.Model):
    _inherit = 'planning.slot'

    @api.model
    def get_view(self, view_id=None, view_type='form', **kwargs):
        res = super().get_view(view_id, view_type, **kwargs)

        if view_type == 'list':
            delete_access = self.env.user.has_group('cll_hr.planning_delete_access')
            doc = etree.XML(res['arch'])

            for node in doc.xpath("//list"):
                if delete_access:
                    node.set('delete', 'true')
                elif not delete_access:
                    node.set('delete', 'false')
            res['arch'] = etree.tostring(doc, encoding='unicode')

        return res
