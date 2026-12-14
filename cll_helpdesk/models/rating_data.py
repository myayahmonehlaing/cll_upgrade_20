# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.addons.rating.models import rating_data
from odoo.tools.float_utils import float_compare

RATING_AVG_STRONGLY_SATISFIED = 5
RATING_AVG_TOP = 4
RATING_AVG_OK = 3
RATING_AVG_MIN = 2
RATING_AVG_STRONGLY_DISSATISFIED = 1

RATING_LIMIT_STRONGLY_SATISFIED = 6
RATING_LIMIT_SATISFIED = 5
RATING_LIMIT_OK = 3
RATING_LIMIT_MIN = 2
RATING_LIMIT_STRONGLY_DISSATISFIED = 1
RATING_TEXT = [
    ('stop', 'Strongly Satisfied'),
    ('top', 'Satisfied'),
    ('ok', 'Okay'),
    ('ko', 'Dissatisfied'),
    ('none', 'No Rating yet'),
    ('sko', 'Strongly Dissatisfied')
]

def _rating_assert_value(rating_value):
    assert 0 <= rating_value <= 7

def _rating_avg_to_text(rating_avg):
    if float_compare(rating_avg, RATING_LIMIT_STRONGLY_SATISFIED, 2) >= 0:
        return 'stop'
    if float_compare(rating_avg, RATING_AVG_TOP, 2) >= 0:
        return 'top'
    if float_compare(rating_avg, RATING_AVG_OK, 2) >= 0:
        return 'ok'
    if float_compare(rating_avg, RATING_AVG_MIN, 2) >= 0:
        return 'ko'
    if float_compare(rating_avg, RATING_LIMIT_STRONGLY_DISSATISFIED, 2) >= 0:
        return 'sko'
    return 'none'

def _rating_to_threshold(rating_value):
    """ From a rating value, return the thresholds in form of 0-1-3-5 used
    notably for images. """
    _rating_assert_value(rating_value)
    if rating_value >= RATING_LIMIT_STRONGLY_SATISFIED:
        return 6
    if rating_value >= RATING_LIMIT_SATISFIED:
        return 5
    if rating_value >= RATING_LIMIT_OK:
        return 3
    if rating_value >= RATING_LIMIT_MIN:
        return 2
    if rating_value >= RATING_LIMIT_STRONGLY_DISSATISFIED:
        return 1
    return 0

def _rating_to_text(rating_value):
    """ From a rating value give a text-based mean value. """
    _rating_assert_value(rating_value)
    if rating_value >= RATING_LIMIT_STRONGLY_SATISFIED:
        return 'stop'
    if rating_value >= RATING_LIMIT_SATISFIED:
        return 'top'
    if rating_value >= RATING_LIMIT_OK:
        return 'ok'
    if rating_value >= RATING_LIMIT_MIN:
        return 'ko'
    if rating_value >= RATING_LIMIT_STRONGLY_DISSATISFIED:
        return 'sko'
    return 'none'

rating_data._rating_assert_value = _rating_assert_value
rating_data._rating_to_threshold = _rating_to_threshold
rating_data._rating_to_text = _rating_to_text
rating_data._rating_avg_to_text = _rating_avg_to_text

