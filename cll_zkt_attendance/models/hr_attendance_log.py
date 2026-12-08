"""ZKT Attendance Log Model"""

# -*- coding: utf-8 -*-
# pylint: disable=too-many-locals,import-error
from datetime import datetime
from logging import getLogger

import pytz
from odoo import SUPERUSER_ID, api, fields, models, modules
from odoo.exceptions import UserError
from psycopg2 import DatabaseError
from pytz import timezone

from ..dataclasses.datamodels import ZktAttendanceRecord
from . import api_client

_logger = getLogger(__name__)


def format_datetime(dt, dt_format="%Y-%m-%d %H:%M:%S") -> str:
    """Format a datetime or string to UTC string using Asia/Rangoon as source timezone.

    Accepts either a datetime object or a string in dt_format. Returns a string
    representation in the same format but converted to UTC.
    """
    punch_time = datetime.strptime(dt, dt_format) if isinstance(dt, str) else dt
    src_tz = timezone("Asia/Rangoon")
    localized_time = src_tz.localize(punch_time, is_dst=None)
    utc_time = localized_time.astimezone(pytz.utc)
    return utc_time.strftime(dt_format)


class ZktRecord(models.Model):
    """ZKT Attendance Log Model"""

    _name = "zkt.record"
    _description = "ZKT Record Logs"

    emp_code = fields.Char("Employee Code")
    first_name = fields.Char("Employee")
    last_name = fields.Char("Last Name")
    nick_name = fields.Char("Nick Name")
    gender = fields.Char(string="Gender")

    dept_code = fields.Char("Department Code")
    dept_name = fields.Char("Company")

    position_code = fields.Char("Position Code")
    position_name = fields.Char("Position Name")

    company_code = fields.Char("Company Code")
    company_name = fields.Char("Company Name")

    att_date = fields.Date("Attendance Date")
    weekday = fields.Char("Weekday")

    first_punch = fields.Char("Check In")
    last_punch = fields.Char("Check Out")
    total_time = fields.Char("Total Time")
    status = fields.Selection(
        [("draft", "Draft"), ("success", "Success"), ("fail", "Failed")],
        default="draft",
    )

    attendance_id = fields.Many2one(
        "hr.attendance", string="Attendance ID", readonly=True
    )
    attendance_count = fields.Integer(
        string="Attendance Count",
        compute="_compute_attendance_count",
    )

    @api.depends("first_name", "first_punch", "last_punch", "att_date")
    def _compute_display_name(self):
        for record in self:
            record.display_name = (
                f"{record.first_name} ({record.att_date} "
                f"{record.first_punch} - {record.last_punch})"
            )

    def get_odoo_attendance(self, fingerprint_ids, start_time, end_time):
        """Fetch existing hr.attendance records for given employees and date range."""
        domain = [
            ("employee_id.x_studio_fingerprint_id", "in", fingerprint_ids),
            "|",
            "|",
            ("check_in", ">=", start_time),
            ("check_in", "<=", end_time),
            ("check_out", ">=", start_time),
            ("check_out", "<=", end_time),
        ]
        return self.env["hr.attendance"].sudo().search(domain)

    @api.model
    def fetch_and_sync_attendance(self, target_date=None):
        """Fetch logs from API and create records if not exist."""
        # Get the maximum record setting
        max_record = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_int("cll_zkt_attendance.maximum_record", default=1000)
        )

        # Method 1: Read the specific config parameter from your XML
        department_data_str = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_str("zkt.department.data", default="-1")
        )

        target_date = target_date or fields.Date.today().strftime("%Y-%m-%d")
        # Use a new registry cursor to avoid interfering with the current transaction
        registry = modules.registry.Registry.new(self.env.cr.dbname)
        with registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, dict(self.env.context))
            try:
                logs = (
                    api_client.get_data(
                        target_date,
                        departments=department_data_str,
                        size=max_record,
                    )
                    or []
                )
                if not logs:
                    _logger.info("No logs fetched for %s", target_date)
                    return False

                _logger.info("Fetched %d logs for date %s", len(logs), target_date)

                # ──────────── BULK CREATE ZKT RECORDS ─────────────
                bulk_data = [
                    ZktAttendanceRecord.model_validate(log).model_dump() for log in logs
                ]
                zkt_records = env["zkt.record"].create(bulk_data)

                # ──────────── BULK SYNC ATTENDANCE ─────────────
                if env.context.get("sync_to_odoo"):
                    env["zkt.record"].sync_attendance(obj=zkt_records, env=env)
                cr.commit()
            except DatabaseError as e:
                cr.rollback()
                _logger.exception("Error creating ZKT log records: %s", e)

        return True

    def sync_attendance(self, obj=None, env=None):
        """Bulk sync ZKT records into hr.attendance."""
        records = obj or self
        env = env or records.env

        emp_codes = tuple({r.emp_code for r in records})
        employees = self._load_employees(env, emp_codes)
        existing_map = self._load_existing_attendance_map(env, records, emp_codes)

        batch_vals, success_records, errors = self._prepare_attendance_vals(
            records, employees, existing_map
        )

        attendances = env["hr.attendance"].sudo().create(batch_vals)
        self._update_zkt_status(success_records, attendances, env)

        if errors and env.context.get("manual_sync"):
            raise UserError("\n".join(errors))

    def _load_employees(self, env, emp_codes):
        employees = (
            env["hr.employee"]
            .sudo()
            .search([("x_studio_fingerprint_id", "in", emp_codes)])
        )
        return {e.x_studio_fingerprint_id: e for e in employees}

    def _load_existing_attendance_map(self, env, records, emp_codes):
        start, end = self._determine_attendance_window(records)

        attendances = records.get_odoo_attendance(emp_codes, start, end)
        tz = timezone(env.user.tz or "Asia/Rangoon")

        result = {}
        for att in attendances:
            emp_id = att.employee_id.id
            result.setdefault(emp_id, set())
            if att.check_in:
                result[emp_id].add(att.check_in.astimezone(tz).date())
            if att.check_out:
                result[emp_id].add(att.check_out.astimezone(tz).date())
        return result

    def _prepare_attendance_vals(self, records, employees, existing_map):
        batch_vals, success, errors = [], [], []

        for rec in records:
            emp = employees.get(rec.emp_code)
            if not emp:
                rec.status = "fail"
                errors.append(f"Employee {rec.emp_code} not found")
                continue

            if rec.att_date in existing_map.get(emp.id, set()):
                rec.status = "fail"
                errors.append(f"Attendance exists for {emp.name} on {rec.att_date}")
                continue

            batch_vals.append(
                {
                    "employee_id": emp.id,
                    "check_in": self._format_dt(rec.att_date, rec.first_punch),
                    "check_out": self._format_dt(rec.att_date, rec.last_punch),
                }
            )
            success.append(rec)

        return batch_vals, success, errors

    def _update_zkt_status(self, zkt_records, attendances, env):
        for rec, att in zip(zkt_records, attendances):
            rec.write({"status": "success", "attendance_id": att.id})
        env.cr.commit()

    def _format_dt(self, date, time):
        if not time:
            return None
        return format_datetime(f"{date} {time}", "%Y-%m-%d %H:%M")

    def _determine_attendance_window(self, records):
        """Return formatted start_time and end_time (UTC string) for given records."""
        att_dates = records.mapped("att_date")
        if not att_dates:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            return format_datetime(now_str), format_datetime(now_str)
        return (
            format_datetime(f"{min(att_dates)} 00:00:00"),
            format_datetime(f"{max(att_dates)} 23:59:59"),
        )

    def _create_attendance(self, env, employee_id, check_in, check_out):
        """Create hr.attendance record with superuser and context flag."""
        return (
            env["hr.attendance"]
            .with_user(SUPERUSER_ID)
            .with_context(from_zkt=True)
            .create(
                {
                    "employee_id": employee_id,
                    "check_in": check_in,
                    "check_out": check_out,
                }
            )
        )

    def action_sync(self):
        """Function to sync attendance when button clicked."""
        self.with_context(manual_sync=True).sync_attendance()
        return True

    def _compute_attendance_count(self):
        """Compute the count of linked attendance records."""
        for rec in self:
            rec.attendance_count = 1 if rec.attendance_id else 0

    def action_view_attendance(self):
        """Function to view linked attendance record."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Attendance Record",
            "view_mode": "form",
            "res_model": "hr.attendance",
            "res_id": self.attendance_id.id,
        }
