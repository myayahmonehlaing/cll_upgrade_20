# Part of Odoo. See LICENSE file for full copyright and licensing details.
from datetime import datetime
from odoo import api, fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    payslip_attachment_ids = fields.Many2many('ir.attachment', compute='_compute_payslip_attachment_ids')
    payslip_attachment_count = fields.Integer(compute='_compute_payslip_attachment_ids',string="Payslip Attachments")

    def copy(self, default=None):
        default = dict(default or {})
        # Exclude groups_id from being copied
        if not self.env.context.get('no_reset_password'):
            default['groups_id'] = [(6, 0, [])]
        return super(ResUsers, self).copy(default=default)

    @property
    def SELF_READABLE_FIELDS(self):
        return super().SELF_READABLE_FIELDS + [

            'payslip_attachment_ids',

        ]

    def _compute_payslip_attachment_ids(self):
        # Get the date_from from config settings
        datetime_from_config = self.env['ir.config_parameter'].sudo().get_param(
            'cll_wage_restriction.payslip_date_from',
            default=False
        )
        attachments = self.env['ir.attachment']
        for user in self:
            if user.employee_id and user.employee_id.payslip_enabled :
                # Build the SQL query with date filter if date_from exists
                query = """
                    SELECT DISTINCT
                    ON (ia.res_id) ia.id
                    FROM ir_attachment ia
                        JOIN hr_payslip hp
                    ON hp.id = ia.res_id
                    WHERE ia.res_model = 'hr.payslip' AND hp.can_view_payslip_attachment = True
                    AND ia.mimetype = 'application/pdf'
                    AND hp.employee_id = %s
                """
                params = [user.employee_id.id]

                # Add date filter if date_from is set
                if datetime_from_config:
                     # Parse the datetime string
                    dt_config = fields.Datetime.to_datetime(datetime_from_config)

                    # Convert to user's timezone and get date
                    user_tz = user.tz or self.env.company.resource_calendar_id.tz or 'UTC'
                    dt_user = fields.Datetime.context_timestamp(user.with_context(tz=user_tz), dt_config)
                    date_from = dt_user.date()
                    query += " AND hp.date_to >= %s"
                    params.append(date_from)

                query += """
                    ORDER BY ia.res_id, ia.create_date DESC, ia.id DESC
                """

                self.env.cr.execute(query, tuple(params))

                attachment_ids = [r[0] for r in self.env.cr.fetchall()]
                attachments = self.env['ir.attachment'].browse(attachment_ids)
        user.payslip_attachment_ids = attachments

    def action_view_payslip_attachments(self):
        self.ensure_one()
        view_id = self.env.ref('cll_wage_restriction.view_attachment_payslip_tree').id
        return {
                'type': 'ir.actions.act_window',
                'name': 'Payslip Attachments',
                'res_model': 'ir.attachment',
                'views': [(view_id, 'list')],
                'view_mode': 'list',
                'domain': [('id', 'in', self.sudo().payslip_attachment_ids.ids)],
                'context': {'create': False},
            }

