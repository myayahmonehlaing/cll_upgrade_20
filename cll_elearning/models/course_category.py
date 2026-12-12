from odoo import models, fields


class ElearningCourseCategory(models.Model):
    _name = 'slide.channel.category'
    _description = 'Slide Channel Category'
    _order = 'name'

    name = fields.Char()
