# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

# Copyright (c) 2005-2006 Axelor SARL. (http://www.axelor.com)

import logging
from collections import namedtuple
from datetime import datetime, time, timedelta

import pytz
from pytz import UTC, timezone

from odoo import _, api, exceptions, fields, models
from odoo.addons.base.models.res_partner import _tz_get
from odoo.tools.date_utils import float_to_time
from odoo.exceptions import UserError, ValidationError
from odoo.tools import format_datetime

from ..utils.tools import convert_to_local, convert_to_utc
from .strategy_model import DateComputationContext, StandardCalendarStrategy, ClinicalCalendarStrategy, PlanningStrategy

_logger = logging.getLogger(__name__)

# Used to agglomerate the attendances in order to find the hour_from and hour_to
# See _compute_date_from_to
DummyAttendance = namedtuple(
    "DummyAttendance", "hour_from, hour_to, dayofweek, day_period, week_type"
)

date_min_time = lambda tz, dt: tz.localize(datetime.combine(dt, time.min))
date_max_time = lambda tz, dt: tz.localize(datetime.combine(dt, time.max))


class HrAttendanceRequest(models.Model):
    _name = "hr.attendance.request"
    _description = "Attendance Request"
    _order = "request_date desc"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _mail_post_access = "read"

    @api.model
    def default_get(self, fields_list):
        defaults = super(HrAttendanceRequest, self).default_get(fields_list)
        # defaults = self._default_get_request_parameters(defaults)
        if "attendance_status_id" in fields_list and not defaults.get(
            "attendance_status_id"
        ):
            lt = self.env["hr.attendance.type"].search([], limit=1)

            if lt:
                defaults["attendance_status_id"] = lt.id
        # if 'state' in fields_list and not defaults.get('state'):
        #     lt = self.env['hr.attendance.type'].browse(defaults.get('attendance_status_id'))
        #     defaults['state'] = 'confirm'

        return defaults

    # description
    name = fields.Char(
        "Description", compute_sudo=False, compute="_compute_description"
    )

    state = fields.Selection(
        [
            ("draft", "To Approve"),
            ("refuse", "Refused"),
            ("validate", "Second Approval"),
            ("validate1", "Approved"),
            ("cancel", "Cancelled"),
        ],
        string="Status",
        tracking=True,
        copy=False,
        default="draft",
        help="The status is set to 'To Submit', when a attendance  request is created."
        + "\nThe status is 'To Approve', when attendance  request is confirmed by user."
        + "\nThe status is 'Refused', when attendance  request is refused by manager."
        + "\nThe status is 'Approved', when attendance  request is approved by manager.",
    )

    # leave type configuration
    attendance_status_id = fields.Many2one(
        "hr.attendance.type",
        store=True,
        string="Request Type",
        required=True,
        readonly=False,
        tracking =True
    )

    employee_id = fields.Many2one(
        "hr.employee",
        store=True,
        string="Employee",
        index=True,
        readonly=False,
        ondelete="restrict",
        required=True,
        default=lambda self: self.env.user.employee_id,
        tracking=True,
    )
    employee_company_id = fields.Many2one(
        related="employee_id.company_id", readonly=True, store=True
    )
    active_employee = fields.Boolean(related="employee_id.active", readonly=True)
    tz_mismatch = fields.Boolean(compute="_compute_tz_mismatch")
    tz = fields.Selection(_tz_get, compute="_compute_tz")
    department_id = fields.Many2one(
        "hr.department",
        compute="_compute_department_id",
        store=True,
        string="Department",
        readonly=False,
        tracking =True
    )
    notes = fields.Text(
        "Reasons",
        readonly=True,
        tracking =True
    )
    # duration
    date_from = fields.Datetime(
        "Start Date",
        compute="_compute_date_from_to",
        store=True,
        readonly=False,
        index=True,
        copy=False,
        tracking=True,
    )
    date_to = fields.Datetime(
        "End Date",
        compute="_compute_date_from_to",
        store=True,
        readonly=False,
        copy=False,
        tracking=True,
    )

    attendance_type_attendance_entry = fields.Selection(
        related="attendance_status_id.attendance_entry", readonly=True
    )
    # Interface fields used when not using hour-based computation
    request_date = fields.Date("Request Date", required=True)
    attendance_in_ids = fields.One2many(
        "hr.attendance", "attendance_in_request_id", readonly=True, string="Attendances In"
    )
    attendance_out_ids = fields.One2many(
        "hr.attendance",
        "attendance_out_request_id",
        readonly=True,
        string="Attendances Out",
    )
    attendance_in_count = fields.Integer(
        compute="_compute_attendance_in_count", string="Number of In Attendances"
    )
    attendance_out_count = fields.Integer(
        compute="_compute_attendance_out_count", string="Number of Out Attendances"
    )

    remark = fields.Text(string="Refused Reason", tracking=True)

    can_approve = fields.Boolean(compute="_compute_can_approve")

    first_approve = fields.Boolean(compute="_compute_first_approve")

    def _compute_can_approve(self):
        for record in self:
            record.can_approve = self.env.user.has_group('cll_hr.access_attendance_request')

    def _compute_first_approve(self):
        for record in self:
            record.first_approve = self.env.user.has_group('cll_hr.group_first_approval_access')

    def _compute_attendance_in_count(self):
        for request in self:
            request.attendance_in_count = len(request.attendance_in_ids)

    def _compute_attendance_out_count(self):
        for request in self:
            request.attendance_out_count = len(request.attendance_out_ids)

    def _get_date_computation_context(self, request):
        """ Returns the appropriate strategy based on the employee's contract type. """
        contract = request.employee_id.sudo().contract_id

        if contract:
            if contract.calendar_type == "standard":
                return DateComputationContext(StandardCalendarStrategy())
            elif contract.calendar_type == "clinical":
                return DateComputationContext(PlanningStrategy())
        return None

    def action_view_in_attendance(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "hr_attendance.hr_attendance_action"
        )
        action["domain"] = [("attendance_in_request_id", "=", self.id)]
        action["views"] = [
            (self.env.ref("hr_attendance.view_attendance_tree").id, "list")
        ]
        return action

    def action_view_out_attendance(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "hr_attendance.hr_attendance_action"
        )
        action["domain"] = [("attendance_out_request_id", "=", self.id)]
        action["views"] = [
            (self.env.ref("hr_attendance.view_attendance_tree").id, "list")
        ]
        return action

    @api.depends_context("uid")
    def _compute_description(self):
        self.check_access_rights("read")
        self.check_access_rule("read")
        for request in self:
            request.name = f"{request.employee_id.name} on  {request.request_date} : {request.attendance_status_id.name} attendance request "

    def _to_utc(self, date, hour, resource):
        hour = float_to_time(float(hour))
        holiday_tz = timezone(resource.tz or self.env.user.tz or "UTC")
        return (
            holiday_tz.localize(datetime.combine(date, hour))
            .astimezone(UTC)
            .replace(tzinfo=None)
        )

    def _get_shift_attendances(self, request_date_from, request_date_to):
        self.ensure_one()
        calendar_att = self.env["resource.calendar.attendance"]
        domain = [
            ("calendar_id", "=", self.employee_id.sudo().resource_calendar_id.id),
            ("display_type", "=", False),
            ("date_from", "=", request_date_from),
        ]
        attendances_from = calendar_att.search(domain).filtered(
            lambda att: att.hour_from != 0.0 or 24.0
        )
        attendances_to = calendar_att.search(domain).filtered(
            lambda att: att.hour_to != 0.0 or 24.0
        )
        if not attendances_from:
            raise exceptions.ValidationError(
                _(
                    "There is no working schedule for %(empl_name)s,on %(date)s to check in.",
                    empl_name=self.employee_id.name,
                    date=self.request_date,
                )
            )

        if not attendances_to:
            raise exceptions.ValidationError(
                _(
                    "There is no working schedule for %(empl_name)s, on %(date)s to check out.",
                    empl_name=self.employee_id.name,
                    date=self.request_date,
                )
            )
        return (attendances_from, attendances_to)

    def _get_office_attendances(
        self, request_date_from, request_date_to, day_period=None
    ):
        self.ensure_one()
        domain = [
            ("calendar_id", "=", self.employee_id.sudo().resource_calendar_id.id),
            ("display_type", "=", False),
            ("day_period", "!=", "lunch"),
        ]

        if day_period:
            domain.append(("day_period", "=", day_period))
        attendances = self.env["resource.calendar.attendance"]._read_group(
            domain,
            ["week_type", "dayofweek", "day_period"],
            ["hour_from:min", "hour_to:max"],
        )

        # Must be sorted by dayofweek ASC and day_period DESC
        attendances = sorted(
            [
                DummyAttendance(hour_from, hour_to, dayofweek, day_period, week_type)
                for week_type, dayofweek, day_period, hour_from, hour_to in attendances
            ],
            key=lambda att: (att.dayofweek, att.day_period != "morning"),
        )

        default_value = DummyAttendance(0, 0, 0, "morning", False)

        if self.employee_id.resource_calendar_id.two_weeks_calendar:
            # find week type of start_date
            start_week_type = self.env["resource.calendar.attendance"].get_week_type(
                request_date_from
            )
            attendance_actual_week = [
                att
                for att in attendances
                if att.week_type is False or int(att.week_type) == start_week_type
            ]
            attendance_actual_next_week = [
                att
                for att in attendances
                if att.week_type is False or int(att.week_type) != start_week_type
            ]
            # First, add days of actual week coming after date_from
            attendance_filtred = [
                att
                for att in attendance_actual_week
                if int(att.dayofweek) >= request_date_from.weekday()
            ]
            # Second, add days of the other type of week
            attendance_filtred += list(attendance_actual_next_week)
            # Third, add days of actual week (to consider days that we have remove first because they coming before date_from)
            attendance_filtred += list(attendance_actual_week)
            end_week_type = self.env["resource.calendar.attendance"].get_week_type(
                request_date_to
            )
            attendance_actual_week = [
                att
                for att in attendances
                if att.week_type is False or int(att.week_type) == end_week_type
            ]
            attendance_actual_next_week = [
                att
                for att in attendances
                if att.week_type is False or int(att.week_type) != end_week_type
            ]
            attendance_filtred_reversed = list(
                reversed(
                    [
                        att
                        for att in attendance_actual_week
                        if int(att.dayofweek) <= request_date_to.weekday()
                    ]
                )
            )
            attendance_filtred_reversed += list(reversed(attendance_actual_next_week))
            attendance_filtred_reversed += list(reversed(attendance_actual_week))

            # find first attendance coming after first_day
            attendance_from = attendance_filtred[0]
            # find last attendance coming before last_day
            attendance_to = attendance_filtred_reversed[0]
        else:
            # find first attendance coming after first_day
            attendance_from = next(
                (
                    att
                    for att in attendances
                    if int(att.dayofweek) >= request_date_from.weekday()
                ),
                attendances[0] if attendances else default_value,
            )
            # find last attendance coming before last_day
            attendance_to = next(
                (
                    att
                    for att in reversed(attendances)
                    if int(att.dayofweek) <= request_date_to.weekday()
                ),
                attendances[-1] if attendances else default_value,
            )
        return (attendance_from, attendance_to)

    def get_planning(self, request_date_from, request_date_to, employee_id):
        planning = self.env["planning.slot"]
        user_tz = pytz.timezone(self.env.user.tz or "UTC")

        # Convert local date to timezone-aware datetime
        local_start = user_tz.localize(
            datetime.combine(request_date_from, datetime.min.time())
        )
        local_end = user_tz.localize(
            datetime.combine(request_date_to, datetime.min.time())
        ) + timedelta(days=1)

        # Convert to UTC and remove timezone information
        utc_start = local_start.astimezone(pytz.UTC).replace(tzinfo=None)
        utc_end = local_end.astimezone(pytz.UTC).replace(tzinfo=None)

        domain = [
            ("resource_id", "=", employee_id),
            ("start_datetime", "<", utc_end),
            ("end_datetime", ">", utc_start),
        ]
        return planning.sudo().search(domain)

    def _adjust_dates(self, start_datetime, end_datetime, request_date):
        local_tz = pytz.timezone(self.env.user.tz or "UTC")
        request_date_min = date_min_time(tz=local_tz, dt=request_date)
        request_date_max = date_max_time(tz=local_tz, dt=request_date)

        # Convert from UTC to local timezone
        start_datetime = convert_to_local(tz=local_tz, dt=start_datetime)

        if not (request_date_min <= start_datetime <= request_date_max):
            start_datetime = request_date_min

        end_datetime = convert_to_local(tz=local_tz, dt=end_datetime)
        if not (request_date_min <= end_datetime <= request_date_max):
            end_datetime = request_date_max

        return convert_to_utc(request_dt=start_datetime), convert_to_utc(
            request_dt=end_datetime
        )

    @api.depends("request_date")
    def _compute_date_from_to(self):
        for request in self:
            context = None

            # Select the appropriate strategy based on calendar type
            if request.employee_id.sudo().calendar_type == 'standard':
                context = DateComputationContext(StandardCalendarStrategy())
            elif request.employee_id.sudo().calendar_type == 'clinical':
                context = DateComputationContext(PlanningStrategy())

            # Execute the strategy to compute dates
            date_from, date_to = context.compute_dates(request)

            # Set the computed values
            request.date_from = date_from
            request.date_to = date_to

    @api.depends("employee_id")
    def _compute_department_id(self):
        for request in self:
            if request.employee_id:
                request.department_id = request.employee_id.department_id
            else:
                request.department_id = False

    @api.depends("tz")
    @api.depends_context("uid")
    def _compute_tz_mismatch(self):
        for request in self:
            request.tz_mismatch = request.tz != self.env.user.tz

    @api.depends('employee_id.tz')
    def _compute_tz(self):
        for request in self:
            tz = self.env.user.tz or 'UTC'
            if request.employee_id:
                tz = request.employee_id._get_tz(request.date_from) or tz
            request.tz = tz

    def _get_calendar(self):
        self.ensure_one()
        return (
            self.employee_id.resource_calendar_id
            or self.env.company.resource_calendar_id
        )

    @api.constrains("request_date", "employee_id")
    def _check_date(self):
        for request in self.filtered("employee_id"):
            domain = [
                ("request_date", "=", request.request_date),
                ("employee_id", "=", request.employee_id.id),
                ("id", "!=", request.id),
                ("attendance_status_id", "=", request.attendance_status_id.id),
                ("state", "not in", ["cancel", "refuse"]),
            ]
            nholidays = self.search_count(domain)
            if nholidays:
                raise ValidationError(
                    _(
                        "You can not set 2 requests that overlaps on the same day for the same employee."
                    )
                    + "\n- %s" % (request.display_name)
                )

    @api.ondelete(at_uninstall=False)
    def _unlink_if_correct_states(self):
        error_message = _("You cannot delete a attendance  which is in %s state")
        state_description_values = {
            elem[0]: elem[1]
            for elem in self._fields["state"]._description_selection(self.env)
        }
        now = fields.Datetime.now()

        if not self.user_has_groups("hr_attendance.group_hr_attendance_user"):
            if any(hol.state not in ["draft", "confirm", "cancel"] for hol in self):
                raise UserError(
                    error_message % state_description_values.get(self[:1].state)
                )
            # if any(hol.date_from < now for hol in self):
            #     raise UserError(_('You cannot delete a attendance  which is in the past'))
        else:
            for attendance in self.filtered(
                lambda attendance: attendance.state
                not in ["draft", "cancel", "confirm"]
            ):
                raise UserError(
                    error_message % (state_description_values.get(attendance.state),)
                )

    def action_first_approve(self):
        self.write({"state": "validate"})

    def action_approve(self, vals={}):
        self.action_create_attendance()
        if vals:
            self.update(vals)
        self.write({"state": "validate1"})

    def get_checkin_record(self, employee_id, request_date, domain=[], limit=1):
        user_tz = pytz.timezone(self.env.user.tz or "UTC")

        # Convert date to local datetime start of day
        local_start = user_tz.localize(
            datetime.combine(request_date, datetime.min.time())
        )
        local_end = local_start + timedelta(days=1)

        # Convert to UTC
        utc_start = local_start.astimezone(pytz.UTC)
        utc_end = local_end.astimezone(pytz.UTC)

        search_domain = [
            ("employee_id", "=", employee_id),
            ("check_in", ">=", utc_start),
            ("check_in", "<", utc_end),
        ]
        if domain:
            search_domain.extend(domain)
        return self.env['hr.attendance'].search(search_domain, order="check_in desc", limit=limit)

    def _update_or_create_attendance(self, request, update_vals, create_vals):
        """Update an existing attendance record or create a new one if none exists."""
        check_in_attendance = self.get_checkin_record(request.employee_id.id, request.request_date)
        if check_in_attendance:
            check_in_attendance.write(update_vals)
            return check_in_attendance
        else:
            return self.env["hr.attendance"].create(create_vals)

    def _handle_both_checkin_checkout(self, request):
        """Handle attendance records for both check-in and check-out."""
        existing_attendances = self.get_checkin_record(request.employee_id.id, request.request_date, limit=0)

        if existing_attendances:
            existing_attendances.sudo().unlink()

        values = {
            "employee_id": request.employee_id.id,
            "attendance_status_id": request.attendance_status_id.id,
            "check_in": request.date_from,
            "check_out": request.date_to,
            "attendance_in_request_id": request.id,
            "attendance_out_request_id": request.id,
        }
        return self.env["hr.attendance"].create(values)

    def action_create_attendance(self):
        for request in self:
            values = {
                "employee_id": request.employee_id.id,
                "attendance_status_id": request.attendance_status_id.id,
            }

            if request.attendance_type_attendance_entry == "check_in":
                return self.sudo()._update_or_create_attendance(
                    request,
                    {"check_in": request.date_from, "attendance_in_request_id": request.id},
                    {**values, "check_in": request.date_from, "attendance_in_request_id": request.id},
                )

            elif request.attendance_type_attendance_entry == "check_out":
                check_in_attendance = self.get_checkin_record(request.employee_id.id, request.request_date)

                if check_in_attendance:
                    check_in_attendance.write({
                        "check_out": request.date_to,
                        "attendance_out_request_id": request.id,
                    })
                    return check_in_attendance
                else:
                    raise exceptions.ValidationError(
                        _(
                            "Cannot create new attendance record for %(empl_name)s, the employee was already checked in on %(datetime)s",
                            empl_name=request.employee_id.name,
                            datetime=format_datetime(self.env, request.date_to, dt_format=False),
                        )
                    )

            else:  # Case for "both check-in and check-out"
                return self._handle_both_checkin_checkout(request)
    def action_refuse(self):
        if self.state != "refuse":
            self.write({"state": "refuse"})

    def action_cancel(self):
        self.state = "cancel"
