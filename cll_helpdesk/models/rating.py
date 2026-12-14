# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models
from . import rating_data
import base64
from odoo.tools.misc import file_open
from odoo.fields import Domain


class RatingMixin(models.AbstractModel):
    """This mixin adds rating statistics to mail.thread that already support ratings."""
    _inherit = 'rating.mixin'

    rating_avg_text = fields.Selection(
        selection_add=[
            ('stop', 'Strongly Satisfied'),('top',),
            ('sko', 'Strongly Dissatisfied'),('none',)
        ]
    )


    @api.depends('rating_ids.res_id', 'rating_ids.rating')
    def _compute_rating_stats(self):
        """ Compute avg and count in one query, as thoses fields will be used together most of the time. """
        domain = self._rating_domain() & Domain('rating', '>=', rating_data.RATING_LIMIT_STRONGLY_DISSATISFIED)
        read_group_res = self.env['rating.rating']._read_group(domain, ['res_id'], aggregates=['__count', 'rating:avg'])  # force average on rating column
        mapping = {res_id: {'rating_count': count, 'rating_avg': rating_avg} for res_id, count, rating_avg in read_group_res}
        for record in self:
            record.rating_count = mapping.get(record.id, {}).get('rating_count', 0)
            record.rating_avg = mapping.get(record.id, {}).get('rating_avg', 0)


class Rating(models.Model):
    _inherit = "rating.rating"

    rating_text = fields.Selection( selection_add=[
            ('stop', 'Strongly Satisfied'),('top',),
            ('sko', 'Strongly Dissatisfied'),('none',)
        ], string='Rating', store=True, compute='_compute_rating_text',
                                  readonly=True)

    _rating_range = models.Constraint(
        'check(rating >= 0 and rating <= 6)',
        'Rating should be between 0 and 6',
    )

    @api.depends('rating', 'rating_text')
    def _compute_rating_image(self):
        self.rating_image_url = False
        self.rating_image = False
        for rating in self:
            rating_image_filename = rating._get_rating_image_filename()
            image_path = f'rating/static/src/img/{rating_image_filename}' if rating.rating_text not in ('stop','ko','sko') \
                else f'cll_helpdesk/static/src/img/{rating_image_filename}'
            rating.rating_image_url = f'/{image_path}'
            try:
                rating.rating_image = base64.b64encode(
                    file_open(image_path, 'rb', filter_ext=('.png',)).read())
            except (IOError, OSError, FileNotFoundError):
                rating.rating_image = False

