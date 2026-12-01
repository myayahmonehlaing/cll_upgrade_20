# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2023-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Mohamed Muzammil VP (odoo@cybrosys.com)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
############################################################################.
import pytz
from datetime import datetime, timedelta
from odoo import fields, models, api


class HrAttendance(models.Model):
    """Inherit the module to add fields and methods"""

    _inherit = "hr.attendance"

    late_check_in = fields.Integer("Late Check In")
    attendance_status_id = fields.Many2one(
        "hr.attendance.type",
        "Attendance Type",
        readonly=True,
    )
    attendance_in_request_id = fields.Many2one(
        "hr.attendance.request", "Attendance In Request"
    )
    attendance_out_request_id = fields.Many2one(
        "hr.attendance.request", "Attendance Out Request"
    )

    early_check_in = fields.Integer("Early Check In", compute="get_early_check_in_out")
    early_check_out = fields.Integer("Early Check Out", compute="get_early_check_in_out")

    @api.model_create_multi
    def create(self, vals_list):
        res = super(HrAttendance, self).create(vals_list)
        for rec in res:
            if rec.check_in:
                rec.late_check_in = rec.get_late_check_in()
        return res

    def write(self, vals):
        res = super().write(vals)
        if vals.get("check_in") or vals.get("check_out"):
            for rec in self:
                if "check_in" in vals:
                    rec.late_check_in = rec.get_late_check_in()
        return res

    def get_calendar_hour(self, calendar_type, dt):
        if calendar_type == "standard":
            return self.employee_id.resource_calendar_id.attendance_ids.filtered(
                lambda att: (
                        (att.dayofweek == str(dt.weekday()) and att.day_period == "morning" and att.hour_from != 0.0)
                        or
                        (att.dayofweek == str(dt.weekday()) and att.day_period == "afternoon" and att.hour_to != 0.0)
                )
            )
        else:
            return self.employee_id.resource_calendar_id.attendance_ids.filtered(
                lambda att: att.date_from == dt.date()
                            and att.day_period == "morning"
                            and att.hour_from != 0.0
            )

    def get_late_check_in(self):
        """Calculate late check-in minutes for each record in the current Odoo model.
        This method iterates through the records and calculates late check-in minutes
        based on the employee's contract schedule. The calculation considers the
        employee's time zone, scheduled check-in time, and the actual check-in time."""
        for rec in self:
            late_check_in = 0.0
            dt = rec.check_in

            if self.env.user.tz in pytz.all_timezones:
                old_tz = pytz.timezone("UTC")
                new_tz = pytz.timezone(self.env.user.tz)
                dt = old_tz.localize(dt).astimezone(new_tz)

            str_time = dt.strftime("%H:%M")
            check_in_date = datetime.strptime(str_time, "%H:%M").time()

            if rec.employee_id.calendar_type == "standard":

                calendar_hour = rec.get_calendar_hour(
                    rec.employee_id.calendar_type, dt
                ).filtered(lambda att: att.day_period == "morning")

                if calendar_hour:

                    scheduled_start_time = datetime.strptime(
                        "{0:02.0f}:{1:02.0f}".format(
                            *divmod(calendar_hour[0].hour_from * 60, 60)
                        ),
                        "%H:%M",
                    ).time()

                    actual_check_in = timedelta(
                        hours=check_in_date.hour, minutes=check_in_date.minute
                    )
                    scheduled_start_time = timedelta(
                        hours=scheduled_start_time.hour, minutes=scheduled_start_time.minute
                    )

                    if actual_check_in > scheduled_start_time:
                        late_minutes = (actual_check_in - scheduled_start_time).total_seconds() / 60
                        late_check_in = late_minutes

            elif rec.employee_id.calendar_type == "clinical":

                planning_slots = self.env["hr.attendance.request"].sudo().get_planning(
                    request_date_from=dt.date(),
                    request_date_to=dt.date(),
                    employee_id=rec.employee_id.resource_id.id,
                )
                start_dt = max(planning_slots.mapped("start_datetime")) if planning_slots else False

                if start_dt and rec.check_in > start_dt:
                    late_minutes = (rec.check_in - start_dt).total_seconds() / 60
                    late_check_in = late_minutes

            rec.late_check_in = late_check_in
            return late_check_in

    def get_early_check_in_out(self):
        """Calculate early check-in and early check-out minutes for each record based on the employee's contract schedule."""
        for rec in self:
            early_check_in = 0.0
            early_check_out = 0.0

            dt_check_in = rec.check_in
            dt_check_out = rec.check_out
            if self.env.user.tz in pytz.all_timezones:
                old_tz = pytz.timezone("UTC")
                new_tz = pytz.timezone(self.env.user.tz)
                dt_check_in = old_tz.localize(dt_check_in).astimezone(new_tz)
                if dt_check_out:
                    dt_check_out = old_tz.localize(dt_check_out).astimezone(new_tz)

            if rec.employee_id.calendar_type == "standard":

                calendar_hours = rec.get_calendar_hour(
                    rec.employee_id.calendar_type, dt_check_in
                )
                if calendar_hours:

                    morning_hour = calendar_hours.filtered(lambda att: att.day_period == "morning")
                    if morning_hour:
                        scheduled_start_time = datetime.strptime(
                            "{0:02.0f}:{1:02.0f}".format(
                                *divmod(morning_hour[0].hour_from * 60, 60)
                            ),
                            "%H:%M",
                        ).time()
                        check_in_time = timedelta(
                            hours=dt_check_in.hour, minutes=dt_check_in.minute
                        )
                        scheduled_start_time = timedelta(
                            hours=scheduled_start_time.hour, minutes=scheduled_start_time.minute
                        )
                        if check_in_time < scheduled_start_time:
                            early_minutes = (scheduled_start_time - check_in_time).total_seconds() / 60
                            early_check_in = early_minutes

                    afternoon_hour = calendar_hours.filtered(lambda att: att.day_period == "afternoon")
                    if afternoon_hour and dt_check_out:
                        scheduled_end_time = datetime.strptime(
                            "{0:02.0f}:{1:02.0f}".format(
                                *divmod(afternoon_hour[0].hour_to * 60, 60)
                            ),
                            "%H:%M",
                        ).time()
                        check_out_time = timedelta(
                            hours=dt_check_out.hour, minutes=dt_check_out.minute
                        )
                        scheduled_end_time = timedelta(
                            hours=scheduled_end_time.hour, minutes=scheduled_end_time.minute
                        )
                        if check_out_time < scheduled_end_time:
                            early_minutes = (scheduled_end_time - check_out_time).total_seconds() / 60
                            early_check_out = early_minutes

            elif rec.employee_id.calendar_type == "clinical":
                planning_slots = self.env["hr.attendance.request"].sudo().get_planning(
                    request_date_from=dt_check_in.date(),
                    request_date_to=dt_check_in.date(),
                    employee_id=rec.employee_id.resource_id.id,
                )
                if planning_slots:
                    # Early check-in
                    start_dt = min(planning_slots.mapped("start_datetime"))
                    if start_dt:
                        start_dt = pytz.UTC.localize(start_dt).astimezone(new_tz)
                        if dt_check_in < start_dt:
                            early_minutes = (start_dt - dt_check_in).total_seconds() / 60
                            early_check_in = early_minutes

                    end_dt = max(planning_slots.mapped("end_datetime"))
                    if end_dt and dt_check_out:
                        end_dt = pytz.UTC.localize(end_dt).astimezone(new_tz)
                        if dt_check_out < end_dt:
                            early_minutes = (end_dt - dt_check_out).total_seconds() / 60
                            early_check_out = early_minutes

            rec.early_check_in = early_check_in
            rec.early_check_out = early_check_out

    def late_check_in_records(self):
        """Function creates records in late.check.in model for the employees
        who were late"""

        for rec in self.sudo().search(
            [
                (
                    "id",
                    "not in",
                    self.env["hr.late.check.in"].sudo().search([]).attendance_id.ids,
                ),
                ("late_check_in", "!=", 0),
            ]
        ):
            late_check_in = rec.sudo().late_check_in
            self.env["hr.late.check.in"].sudo().create(
                {
                    "employee_id": rec.employee_id.id,
                    "late_minutes": late_check_in,
                    "date": rec.check_in.date(),
                    "attendance_id": rec.id,
                }
            )
