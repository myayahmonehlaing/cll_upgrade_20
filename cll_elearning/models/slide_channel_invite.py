from odoo import api, fields, models


class SlideChannelInvite(models.TransientModel):
    _inherit = 'slide.channel.invite'

    employee_ids = fields.Many2many(
        'hr.employee',
        string='Recipient Employees'
    )

    @api.onchange('employee_ids')
    def _onchange_employee_ids(self):
        partners = self.env['res.partner']

        for emp in self.employee_ids:
            if emp.user_id and emp.user_id.partner_id:
                partners |= emp.user_id.partner_id
            elif emp.work_contact_id:
                partners |= emp.work_contact_id

        self.partner_ids = partners
