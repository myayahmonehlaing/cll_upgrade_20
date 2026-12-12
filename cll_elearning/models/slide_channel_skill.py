from odoo import models, fields


class SlideChannelSkill(models.Model):
    _name = 'slide.channel.skill'
    _description = 'Course Skill Mapping'

    channel_id = fields.Many2one('slide.channel', ondelete='cascade')
    skill_type_id = fields.Many2one('hr.skill.type', string='Skill Type')
    skill_id = fields.Many2one('hr.skill', string='Skill', domain="[('skill_type_id', '=', skill_type_id)]")
    target_level_id = fields.Many2one('hr.skill.level', string='Target Level',
                                      domain="[('skill_type_id', '=', skill_type_id)]")
