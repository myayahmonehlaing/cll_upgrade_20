# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, tools, SUPERUSER_ID, _

class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    def _render_qweb_pdf(self, report_ref, res_ids=None, data=None):

        if report_ref == 'survey.certification_report_view' and res_ids:
            certification = self.env['survey.certification'].sudo().search([
                ('succeeded_input_id', '=', res_ids[0])
            ], limit=1)
            if certification:
                report_ref = 'cll_elearning.certification_report_view'
                res_ids = list((certification.id,))

        return super()._render_qweb_pdf(report_ref, res_ids, data)
