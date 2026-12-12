# Part of Odoo. See LICENSE file for full copyright and licensing details.

from collections import defaultdict
from datetime import date, datetime, time, timedelta, UTC
from odoo import api, fields, models, _


class HrEmployeeBase(models.AbstractModel):
    _inherit = "hr.employee.base"

