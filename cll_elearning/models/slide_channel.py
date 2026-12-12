# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, tools, _
from odoo.exceptions import UserError

class Channel(models.Model):
    _inherit = 'slide.channel'

    instructor_id = fields.Many2one('res.users', default=lambda self: self.env.user.id)
    status = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('publish', 'Published'),
    ], default='draft', string='Status', copy=False
    )
    category_id = fields.Many2one('slide.channel.category', string='Course Category')
    skill_line_ids = fields.One2many('slide.channel.skill', 'channel_id', string='Skill on Completion')
    channel_partner_ids = fields.One2many(
        'slide.channel.partner',
        'channel_id',
        string='Enrolled Attendees Information',
        domain=[('member_status', '!=', 'invited')],
        groups='cll_elearning.group_website_slides_instructor'
    )
    def action_submit(self):
        self.write({'status': 'pending', })

    def action_publish(self):
        self.write({
            'status': 'publish',
            'is_published': True,
        })
        self.mapped('slide_ids').write({
            'is_published': True,
        })

    def action_draft(self):
        self.write({
            'status': 'draft',
            'is_published': False,
        })
        self.mapped('slide_ids').write({
            'is_published': False,
        })

    @api.model_create_multi
    def create(self, vals_list):
        channels = super().create(vals_list)

        for channel in channels:
            if channel.user_id:
                attendee = self.env['slide.channel.partner'].sudo().search([
                    ('channel_id', '=', channel.id),
                    ('partner_id', '=', channel.user_id.partner_id.id),
                ])
                attendee.sudo().unlink()

        return channels

    @api.depends('channel_type', 'user_id', 'can_upload')
    @api.depends_context('uid')
    def _compute_can_publish(self):
        super()._compute_can_publish()
        for record in self:
            if self.env.user.has_group('cll_elearning.group_website_slides_pc_hr'):
                record.can_publish = True

    @api.ondelete(at_uninstall=False)
    def _unlink_except_draft_channel(self):
        for record in self:
            if record.status != 'draft':
                raise UserError(
                    _("You cannot delete a course that is not in draft state.")
                )

class Channel(models.Model):
    _inherit = 'slide.channel.partner'

    certified_date = fields.Date('Certification Issued Date')
    instructor_id = fields.Many2one('res.users', string='Instructor', related='channel_id.instructor_id')
    total_learning_hours = fields.Float(string="Total Learning Hours", related='channel_id.total_time', digits=(10, 2),
                                        store=True)
    completed_learning_hours = fields.Float(string="Completed Learning Hours",
                                            compute="_compute_completed_learning_hours", digits=(10, 2), store=True)
    partner_id = fields.Many2one('res.partner', string="Employee", index=True, required=True, ondelete='cascade')

    @api.depends('completion')
    def _compute_completed_learning_hours(self):
        SlidePartner = self.env['slide.slide.partner']
        for record in self:
            record.completed_learning_hours = sum(
                SlidePartner.search([
                    ('partner_id', '=', record.partner_id.id),
                    ('channel_id', '=', record.channel_id.id),
                    ('completed', '=', True),
                ]).mapped('slide_id.completion_time')
            )

    def _recompute_completion(self):
        res = super()._recompute_completion()

        completed = self.filtered(lambda m: m.member_status == 'completed')
        if not completed:
            return res

        Skill = self.env['hr.employee.skill'].sudo()

        for membership in completed:
            employee = self.env['hr.employee'].sudo().search([
                '|',
                ('user_id.partner_id', '=', membership.partner_id.id),
                ('work_contact_id', '=', membership.partner_id.id),
            ], limit=1)

            if not employee:
                continue

            for line in membership.channel_id.skill_line_ids:
                if not (line.skill_type_id and line.skill_id and line.target_level_id):
                    continue

                existing = Skill.search([
                    ('employee_id', '=', employee.id),
                    ('skill_id', '=', line.skill_id.id),
                ], limit=1)

                vals = {
                    'employee_id': employee.id,
                    'skill_type_id': line.skill_type_id.id,
                    'skill_id': line.skill_id.id,
                    'skill_level_id': line.target_level_id.id,
                    'level_progress': 100,
                }

                if existing:
                    existing.write(vals)
                else:
                    Skill.create(vals)

        return res


class SlidePartnerRelation(models.Model):
    _inherit = 'slide.slide.partner'

    certification_id = fields.Many2one('survey.certification')

    def write(self, values):
        certification_slide = self.env['slide.slide.partner']
        if 'completed' in values:
            if values.get('completed'):
                certification_slide = self.filtered(
                    lambda slide_partner: slide_partner.completed != values['completed'] and
                                          slide_partner.slide_category == 'certification')
        if certification_slide:
            certification_id = self.sudo().create_survey_certification_record(certification_slide)
            values.update({
                'certification_id': certification_id.id if certification_id else None,
            })
        return super(SlidePartnerRelation, self).write(values)

    def create_survey_certification_record(self, slide):
        survey_certification = self.env['survey.certification']
        succeesed_input = self.get_succeesed_input(slide)
        if succeesed_input:
            certification_id = survey_certification.create({
                'date': fields.Date.today(),
                'partner_id': self.partner_id.id,
                'channel_id': self.channel_id.id,
                'survey_id': slide.slide_id.survey_id.id,
                'certification_template_id': slide.slide_id.survey_id.certification_template_id.id,
                'succeeded_input_id': succeesed_input.id,
            })
            self.update_certification_date()
            return certification_id
        return False

    def get_succeesed_input(self, slide):

        return self.env['survey.user_input'].sudo().search([
            ('partner_id', '=', self.partner_id.id),
            ('survey_id', '=', slide.slide_id.survey_id.id),
            ('scoring_success', '=', True)
        ], limit=1) or False

    def update_certification_date(self):
        slide_channel_partner = self.env['slide.channel.partner'].sudo().search([
            ('partner_id', '=', self.partner_id.id),
            ('channel_id', '=', self.channel_id.id),
            ('active', '=', True),
        ], limit=1)
        slide_channel_partner.write({'certified_date': fields.Date.today()})
