from odoo import api, fields, models,_


class SurveyCertification(models.Model):
    _name = 'survey.certification'
    _description = 'Survey Certifications'

    name = fields.Char(string="Name")
    channel_id = fields.Many2one('slide.channel', string='Course', index=True, required=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', index=True, required=True, ondelete='cascade')
    channel_user_id = fields.Many2one('res.users', string='Responsible', related='channel_id.user_id',store=True)
    date = fields.Datetime(string='Date of Certification')
    certification_template_id = fields.Many2one('survey.certification.template')
    survey_id = fields.Many2one('survey.survey', index=True)
    succeeded_input_id = fields.Many2one('survey.user_input', string='Succeeded User Input',index=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('certification_template_id'):
                sequence_id = self.env['survey.certification.template'].browse(vals['certification_template_id']).sequence_id
                vals['name'] = sequence_id.next_by_id()
        return super().create(vals_list)

class SurveySignature(models.Model):
    _name = 'survey.certification.signature'
    _description = 'Authorized Signatures'

    name = fields.Char(string="Name")
    job_position = fields.Char(string="Job Position")
    signature = fields.Binary(string='Signature',store=True)


class CertificationTemplate(models.Model):
    _name = 'survey.certification.template'
    _description = 'Certification Templates'

    name = fields.Char(string="Name")
    prefix = fields.Char(string="Prefix Code")
    report_layout_id = fields.Many2one('ir.ui.view', string='Certification Template',domain=[('type', '=', 'qweb')])
    sequence_id = fields.Many2one('ir.sequence', 'Sequence')
    automated_sequence = fields.Boolean('Automated Sequence?',
        help="If checked, the certification template will have an automated generated name based on the given code.")
    signature_ids = fields.Many2many('survey.certification.signature','certificate_template_signature_rel', 'template_id', 'signature_id',)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('automated_sequence'):
                sequence = self.env['ir.sequence'].create({
                    'name': _('Certification Sequence') + ' ' + vals['prefix'],
                    'padding': 5,
                    'prefix': vals['prefix'],
                    'suffix': '/%(year)s',
                    'use_date_range': True,

                })
                vals['sequence_id'] = sequence.id
        return super().create(vals_list)




