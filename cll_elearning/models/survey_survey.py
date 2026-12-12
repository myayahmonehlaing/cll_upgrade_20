from odoo import api, fields, models,_

class SurveyTemplate(models.Model):
    _inherit = 'survey.survey'

    certification_template_id = fields.Many2one('survey.certification.template')
    instructor_id = fields.Many2one('res.users',default=lambda self: self.env.user.id)