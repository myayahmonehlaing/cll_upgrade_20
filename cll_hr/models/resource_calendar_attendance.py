# -*- coding:utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, api

class ResourceCalendarAttendance(models.Model):
    _inherit = 'resource.calendar.attendance'

    @api.depends('day_period', 'hour_from', 'hour_to')
    def _compute_duration_days(self):
        for attendance in self:
            if attendance.day_period == 'lunch':
                attendance.duration_days = 0
            else:
                duration_days = 0.5
                if attendance.calendar_id.hours_per_day and attendance.duration_hours <= attendance.calendar_id.hours_per_day * 3 / 4:
                    duration_days =1
                attendance.duration_days = duration_days
