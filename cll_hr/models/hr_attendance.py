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
from datetime import datetime, time, timedelta
from odoo import fields, models, api


class HrAttendance(models.Model):
    """Inherit the module to add fields and methods"""

    _inherit = "hr.attendance"

    late_check_in = fields.Integer("Late Minutes",)
    attendance_status_id = fields.Many2one(
        "hr.attendance.type",
        "Attendance Type",
        readonly=True,
    )
    attendance_in_request_id = fields.Many2one(
        "hr.attendance.request", "Attendance Request"
    )
    attendance_out_request_id = fields.Many2one(
        "hr.attendance.request", "Attendance Request "
    )

    early_check_in = fields.Float("Early Check In",)
    early_check_out = fields.Float("Early Out",)

    @api.model_create_multi
    def create(self, vals_list):
        res = super(HrAttendance, self).create(vals_list)
        for rec in res:
            if rec.check_in:
                rec.late_check_in = rec.get_late_check_in()
            if rec.check_out:
                rec.early_check_out = rec.get_early_check_out()
        return res

    def write(self, vals):
        res = super().write(vals)
        if vals.get("check_in") or vals.get("check_out"):
            for rec in self:
                if "check_in" in vals:
                    rec.late_check_in = rec.get_late_check_in()
                if "check_out" in vals:
                    rec.early_check_out = rec.get_early_check_out()
        return res

    def get_calendar_hour(self, calendar_type, dt):
        if calendar_type == "standard":
            return self.employee_id.contract_id.resource_calendar_id.attendance_ids.filtered(
                lambda att: (
                        (att.dayofweek == str(dt.weekday()) and att.day_period == "morning" and att.hour_from != 0.0)
                        or
                        (att.dayofweek == str(dt.weekday()) and att.day_period == "afternoon" and att.hour_to != 0.0)
                )
            )
        else:
            return self.employee_id.contract_id.resource_calendar_id.attendance_ids.filtered(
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
            work_date = dt.date()

            if rec.employee_id.contract_id.calendar_type == "standard":

                calendar_hours = rec.get_calendar_hour(
                    rec.employee_id.contract_id.calendar_type, dt
                )

                if self._has_half_leave(rec.employee_id, work_date,period='am'):
                    period = "afternoon"
                else:
                    period = "morning"

                calendar_hour = calendar_hours.filtered(
                    lambda att: att.day_period == period
                ).sorted("hour_from")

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

            elif rec.employee_id.contract_id.calendar_type == "clinical":
                employee = rec.employee_id
                template = self._get_clinical_template(employee, work_date)

                if template:
                    if self._has_half_leave(employee, work_date,period='am'):
                        planned = template.second_start_time
                    else:
                        planned = template.start_time

                    actual_check_in = timedelta(
                        hours=dt.hour,
                        minutes=dt.minute,
                        seconds=dt.second,
                    )
                    planned_hour = int(planned)
                    planned_minute = round((planned - planned_hour) * 60)
                    scheduled_start_time = timedelta(
                        hours=planned_hour,
                        minutes=planned_minute,
                    )
                    if actual_check_in > scheduled_start_time:
                        late_minutes = (
                                        actual_check_in - scheduled_start_time
                                       ).total_seconds() / 60
                        late_check_in = late_minutes

            return late_check_in

    def get_early_check_out(self):
        """Calculate early check-out minutes based on the employee's contract schedule."""
        for rec in self:
            if not rec.check_out:
                continue

            employee = rec.employee_id
            contract = employee.contract_id
            dt_check_out = pytz.utc.localize(rec.check_out).astimezone(
                pytz.timezone(self.env.user.tz)
            ) if self.env.user.tz in pytz.all_timezones else rec.check_out

            work_date = dt_check_out.date()
            has_afternoon_leave = self._has_half_leave(employee, work_date,period='pm')
            if contract.calendar_type == "standard":
                calendar_hours = rec.get_calendar_hour(contract.calendar_type, dt_check_out)
                hours = calendar_hours.filtered(
                    lambda att: att.day_period == ("morning" if has_afternoon_leave else "afternoon")
                ).sorted("hour_to")

                if not hours:
                    continue

                planned = hours[0].hour_to
                planned_time = timedelta(minutes=round(planned * 60))

            elif contract.calendar_type == "clinical":
                template = self._get_clinical_template(employee, work_date)
                if not template:
                    continue

                planned = template.first_end_time if has_afternoon_leave else template.end_time
                planned_time = timedelta(
                    hours=int(planned),
                    minutes=round((planned % 1) * 60),
                )
            else:
                continue

            actual_time = timedelta(
                hours=dt_check_out.hour,
                minutes=dt_check_out.minute,
                seconds=dt_check_out.second,
            )

            return max(0, (planned_time - actual_time).total_seconds() / 60)

        return 0.0

    def _has_half_leave(self, employee, work_date,period):
        """True if the employee has an approved morning half-day leave on work_date."""
        return bool(self.env['hr.leave'].sudo().search_count([
            ('employee_id', '=', employee.id),
            ('state', 'in', ('validate', 'validate1')),
            ('request_unit_half', '=', True),
            ('request_date_from_period', '=', period),
            ('request_date_from', '<=', work_date),
            ('request_date_to', '>=', work_date),
        ]))


    def _get_clinical_template(self, employee, work_date):
        """Return the planning.slot.template for the employee's first slot on work_date.
        Returns an empty recordset if there is no slot or no template."""
        tz = pytz.timezone(employee.tz or self.env.user.tz or "UTC")
        day_start = tz.localize(datetime.combine(work_date, time.min))
        day_end = day_start + timedelta(days=1)
        utc_start = day_start.astimezone(pytz.UTC).replace(tzinfo=None)
        utc_end = day_end.astimezone(pytz.UTC).replace(tzinfo=None)

        slots = self.env["planning.slot"].sudo().search([
            ("resource_id", "=", employee.resource_id.id),
            ("role_id", "!=", False),
            ("start_datetime", "<", utc_end),
            ("end_datetime", ">", utc_start),
        ], order="start_datetime", limit=1)
        slot = slots[:1]
        if not slot:
            return self.env["planning.slot.template"]

        return self.env["planning.slot.template"].sudo().search(
            [("role_id", "=", slot.role_id.id)], order="id", limit=1
        )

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

    def get_early_check_in(self):
        return