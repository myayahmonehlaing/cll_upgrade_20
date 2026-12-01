# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models

class HrWorkEntryType(models.Model):
    _inherit = "hr.work.entry.type"

    def _leave_approval_condition_domain(self):
        condition_ids = self.env['approval.condition'].search(
            [("rule_id.model_id.model", "=",'hr.leave'),("mandatory", "=", False)]
        )
        return [("id", "in", condition_ids.ids)] if condition_ids else None

    leave_approval_id = fields.Many2one(comodel_name='approval.condition', string='Approver',
                                                    domain=_leave_approval_condition_domain,
                                                    company_dependent=True, )