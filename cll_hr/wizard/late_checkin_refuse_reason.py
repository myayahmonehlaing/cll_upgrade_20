# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class LateCheckInRefuseWizard(models.TransientModel):
    """This wizard can be launched from an he.expense (an expense line)
    or from an hr.expense.sheet (En expense report)
    'hr_expense_refuse_model' must be passed in the context to differentiate
    the right model to use.
    """

    _name = "late.checkin.refuse.wizard"
    _description = "Late Check In Refuse Reason Wizard"

    reason = fields.Char(string='Reason', required=True)
    late_checkin_id = fields.Many2one('hr.late.check.in')

    @api.model
    def default_get(self, fields):
        res = super(LateCheckInRefuseWizard, self).default_get(fields)
        active_ids = self.env.context.get('active_ids', [])
        res.update({
            'late_checkin_id': active_ids[0] if active_ids else False,

        })
        return res

    def late_checkin_refuse_reason(self):
        self.ensure_one()
        if self.late_checkin_id:
            self.late_checkin_id.action_refuse(self.reason)
        return {'type': 'ir.actions.act_window_close'}