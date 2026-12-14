# -*- coding: utf-8 -*-
# pylint: disable=missing-function-docstring, missing-class-docstring, missing-module-docstring, too-many-branches
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import IntEnum
from itertools import filterfalse

import pandas as pd
import pytz
import requests
from pytz import timezone

from odoo import fields, models, SUPERUSER_ID

_logger = logging.getLogger(__name__)

min_punch_time = lambda x: x and min(x, key=lambda c: c["punch_time"])
max_punch_time = lambda x: x and max(x, key=lambda c: c["punch_time"])


DT_FORMAT = "%Y-%m-%d %H:%M:%S"

verify_dict = lambda item, lst: lst.append(item) if isinstance(item, dict) else None

filter_list = lambda l: list(filterfalse(lambda x: x is None, l))


class AttendanceType(IntEnum):
    check_in = 1
    check_out = 2


@dataclass
class ZKTPayload:
    start_time: str
    end_time: str
    url: str
    headers: dict
    page_size: int


@staticmethod
def parse_float_time(value):
    values = value.split(".")

    hours = int(values[0])
    if len(values) == 2:
        decimal_part = float("0." + values[1])
        minutes = int(decimal_part * 60)
        seconds = round(decimal_part * 3600) % 60
    else:
        minutes = 0
        seconds = 0

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


@staticmethod
def format_datetime(dt, dt_format=DT_FORMAT) -> str:
    """Format datetime according to user timezone."""
    punch_time = datetime.strptime(dt, dt_format)
    user_tz = timezone("Asia/Rangoon")  # Use 'Asia/Rangoon' as default timezone
    localized_time = user_tz.localize(punch_time, is_dst=None)
    utc_time = localized_time.astimezone(pytz.utc)
    return utc_time.strftime(dt_format)


@staticmethod
def get_punch_dict(num_states=6) -> dict:
    return dict(map(lambda i: (str(i), []), range(num_states)))


@staticmethod
def create_punch_dict(num_states=6) -> dict:
    """Creates a dictionary with keys as punch states and values as empty DataFrames."""
    return {str(i): pd.DataFrame() for i in range(num_states)}


class CllZKApi(models.Model):
    _name = "cll.zk.api"
    _description = "ZKT API"

    name = fields.Char(string="Name", required=True)
    ip = fields.Char(string="IP", required=True)
    port_no = fields.Integer(string="Port No", required=True)
    user_name = fields.Char(string="User Name")
    password = fields.Char("Password")

    def get_url(self) -> str:
        return "http://" + self.ip + ":" + str(self.port_no)

    @staticmethod
    def get_content_type() -> str:
        return "application/json"

    def get_token(self) -> str:
        content_type = self.get_content_type()
        url = self.get_url() + "/api-token-auth/"

        headers = {
            "Content-Type": content_type,
        }
        data = {
            "username": self.user_name,
            "password": self.password,
        }
        response = requests.post(url, data=json.dumps(data), headers=headers)
        token_dict = json.loads(response.text)
        return token_dict["token"]

    def _get_attendances(
        self, days: int, employee_id: int, attendance_type: AttendanceType
    ) -> models.Model:
        # Fetch user timezone from Odoo context
        user_tz = (
            self.env.user.tz or "Asia/Rangoon"
        )  # Default to Rangoon if no timezone set
        user_timezone = timezone(user_tz)
        # Get current time in UTC and adjust it to user timezone
        current_user_dt = fields.Date.context_today(self)

        today = current_user_dt - timedelta(days=days)

        attendances = self.env["hr.attendance"].search(
            [("employee_id", "=", employee_id)]
        )
        if attendances:
            if attendance_type == AttendanceType.check_in.value:
                today_attendance = attendances.filtered(
                    lambda r: r.check_in
                    and r.check_in.astimezone(user_timezone).date() == today
                )
                if today_attendance:
                    min_check_in_record = min(today_attendance, key=lambda r: r.check_in)
                    _logger.debug(f"Min Check-in record: {min_check_in_record}")
                    return min_check_in_record

            elif attendance_type == AttendanceType.check_out.value:
                max_check_out_record = max_no_check_out_record = min_no_check_out_recent_record = False
                check_out_today = attendances.filtered(
                    lambda r: r.check_out
                    and r.check_out.astimezone(user_timezone).date() == today
                )
                check_in_no_checkout_today = attendances.filtered(
                    lambda r: r.check_in
                    and r.check_in.astimezone(user_timezone).date() == today
                    and not r.check_out
                )
                check_in_no_checkout_yesterday = attendances.filtered(
                    lambda r: r.check_in
                    and r.check_in.astimezone(user_timezone).date()
                    == today - timedelta(days=1)
                    and not r.check_out
                )
                if check_out_today:
                    max_check_out_record = max(check_out_today, key=lambda r: r.check_out)
                    _logger.debug(f"Max Check-out record: {max_check_out_record}")
                if check_in_no_checkout_today:
                    max_no_check_out_record = max(check_in_no_checkout_today, key=lambda r: r.check_out)
                    _logger.debug(f"Max Checkout record: {max_no_check_out_record}")
                if check_in_no_checkout_yesterday:
                    min_no_check_out_recent_record = min(check_in_no_checkout_yesterday, key=lambda r: r.check_out)
                    _logger.debug(f"Min Recent Checkin record: {min_no_check_out_recent_record}")
                return (
                    max_check_out_record,
                    max_no_check_out_record,
                    min_no_check_out_recent_record,
                )
        return (
            False
            if attendance_type == AttendanceType.check_in.value
            else (False, False, False)
        )

    def _process_checkin(self, employee_id: int, days: int, checkin_time: str) -> dict:
        check_in_att = self._get_attendances(
            employee_id=employee_id,
            days=days,
            attendance_type=AttendanceType.check_in.value,
        )

        if not check_in_att:
            check_in_local_time = format_datetime(dt=checkin_time)
            return {"employee_id": employee_id, "check_in": check_in_local_time}

    def _get_attendance_type(self) -> models.Model:
        return (
            self.env["hr.work.entry.type"]
            .sudo()
            .search([("code", "=", "WORK100")], limit=1)
        )

    def _get_utc_in_time(self, calendar_attendance, punch_date) -> datetime:
        check_in_time = datetime.combine(punch_date, datetime.min.time())
        # if calendar_attendance:
        #     check_in_time = punch_date.strftime("%Y-%m-%d ") + parse_float_time(
        #         str(calendar_attendance.hour_from)
        #     )
        return check_in_time

    def _process_checkout(
        self, checkout_time: str, employee: int, days: int, checkin_time: str
    ):
        check_out_local_time = format_datetime(dt=checkout_time)
        # Assuming check_out_local_time is a string in the format "YYYY-MM-DD HH:MM:SS"
        check_out_local_time_dt = datetime.strptime(check_out_local_time, DT_FORMAT)
        (
            check_out_today,
            today_check_in_no_checkout,
            last_check_in_no_checkout,
        ) = self._get_attendances(
            employee_id=employee,
            days=days,
            attendance_type=AttendanceType.check_out.value,
        )

        # Directly update for the first two conditions
        if (
            today_check_in_no_checkout
            and check_out_local_time_dt > today_check_in_no_checkout.check_in
        ):
            today_check_in_no_checkout.with_context(from_zkt=True).write({"check_out": check_out_local_time})
        elif (
            last_check_in_no_checkout
            and today_check_in_no_checkout
            and check_out_local_time_dt < today_check_in_no_checkout.check_in
        ):
            last_check_in_no_checkout.with_context(from_zkt=True).write({"check_out": check_out_local_time})
        elif last_check_in_no_checkout:
            last_check_in_no_checkout.with_context(from_zkt=True).write({"check_out": check_out_local_time})

        # For check_out_today, update only if its check_out is less than check_out_local_time_dt
        elif check_out_today and check_out_today.check_out < check_out_local_time_dt:
            check_out_today.with_context(from_zkt=True).write({"check_out": check_out_local_time})

        # # Additional logic based on check-in time
        # elif checkin_time:
        #     self._update_based_on_checkin_time(
        #         checkin_time,
        #         check_out_local_time,
        #         last_check_in_no_checkout,
        #         today_check_in_no_checkout,
        #     )

        # Case when no check-in/out records exist for the day
        elif not any(
            [last_check_in_no_checkout, today_check_in_no_checkout, check_out_today]
        ):
            return self._handle_no_attendance_records(checkout_time, employee)

    def _handle_no_attendance_records(self, checkout_time: str, employee: int) -> dict:
        employee_id = self.env["hr.employee"].browse(employee)
        punch_time = datetime.strptime(checkout_time, DT_FORMAT).date()
        calendar_att = employee_id.resource_calendar_id.attendance_ids.filtered(
            lambda att: att.date_from
            and att.date_from == punch_time
            and att.work_entry_type_id.id == self._get_attendance_type().id
        )
        utc_in_time = self._get_utc_in_time(
            calendar_attendance=calendar_att, punch_date=punch_time
        )
        return {
            "employee_id": employee,
            "check_in": format_datetime(utc_in_time.strftime(DT_FORMAT)),
            "check_out": format_datetime(dt=checkout_time),
        }

    def _update_based_on_checkin_time(
        self,
        checkin_time: str,
        check_out_local_time: str,
        last_check_in_no_checkout: models.Model,
        today_check_in_no_checkout: models.Model,
    ) -> None:
        check_in_local_time = format_datetime(dt=checkin_time)
        record_to_update = None
        if last_check_in_no_checkout and check_in_local_time > check_out_local_time:
            record_to_update = last_check_in_no_checkout
        elif today_check_in_no_checkout and check_in_local_time < check_out_local_time:
            record_to_update = today_check_in_no_checkout

        if record_to_update:
            record_to_update.with_context(from_zkt=True).write({"check_out": check_out_local_time})

    @classmethod
    def _fetch_data(cls, payload: ZKTPayload):
        page_number = 1
        data_list = []
        while True:
            filter_params = {
                "start_time": payload.start_time,
                "end_time": payload.end_time,
                "page": page_number,
                "page_size": payload.page_size,
            }
            _logger.info("Fetching data from ZKT Devices")
            try:
                response = requests.get(
                    url=payload.url, params=filter_params, headers=payload.headers
                )
                response.raise_for_status()
            except requests.RequestException as e:
                _logger.error(f"Request failed: {e}")
                break

            try:
                response_data = response.json()
            except json.JSONDecodeError as e:
                _logger.error("Failed to parse JSON response: %s", e)
                break

            zk_data = response_data.get("data")
            if zk_data is None:
                _logger.error("Response JSON does not have 'data' key")
                break

            if not zk_data:
                _logger.info("No more data to fetch")
                break

            data_list.extend(zk_data)
            page_number += 1
            if len(zk_data) < payload.page_size:
                _logger.info("Fetched last page of data")
                break

        return data_list

    def fetch_and_process_attendance(
        self,
        start_time: str,
        end_time: str,
        url: str,
        headers: dict,
        page_size: int
    )-> dict:
        all_data = self._fetch_data(
            ZKTPayload(
                start_time=start_time,
                end_time=end_time,
                url=url,
                headers=headers,
                page_size=page_size,
            )
        )
        # Convert all_data to pandas DataFrame
        df = pd.DataFrame(all_data)

        # Process data into punch states
        data = create_punch_dict()
        if not df.empty:
            for punch_state in data.keys():
                filtered_df = df[df["punch_state"] == punch_state]
                data[punch_state] = filtered_df

        print(df)
        return data

    def process_check_in(self, employee_id: int, data: dict, days: int) -> dict:
        check_in_df = data["0"]
        if not check_in_df.empty:
            check_in_time_str = check_in_df["punch_time"].min()
            check_in_result = self._process_checkin(
                employee_id=employee_id,
                days=days,
                checkin_time=check_in_time_str,
            )
            if isinstance(check_in_result, dict):
                return check_in_result

    def process_check_out(
        self, employee_id: int, data: dict, days: int, check_in_time: str
    ) -> dict:
        check_out_df = data["1"]
        if not check_out_df.empty:
            # Convert punch_time to datetime
            check_out_result = self._process_checkout(
                checkout_time=check_out_df["punch_time"].max(),
                employee=employee_id,
                days=days,
                checkin_time=check_in_time,
            )
            if isinstance(check_out_result, dict):
                return check_out_result

    def prepare_employee_data_map(self, data: dict, employees: models.Model) -> dict:
        employee_data_map = {}
        for punch_state, df in data.items():
            if not df.empty and "emp_code" in df.columns:
                for emp_code in df["emp_code"].unique():
                    employee = employees.filtered(
                        lambda e: e.x_studio_fingerprint_id == emp_code
                    )
                    if employee:
                        if employee.id not in employee_data_map:
                            employee_data_map[employee.id] = create_punch_dict()

                        employee_data_map[employee.id][punch_state] = df[
                            df["emp_code"] == emp_code
                        ]
        return employee_data_map

    def cron_get_zk_attendance(self, days: int = 0, domain=[], page_size: int=1000) -> None:
        today = fields.Date.today() - timedelta(days=days)
        str_date = today.strftime("%Y-%m-%d")
        start_time = str_date + " 00:00:00"
        end_time = str_date + " 23:59:59"
        api = self.search([])[0]

        if api:
            url = api.get_url() + "/iclock/api/transactions/"
            headers = {
                "Content-Type": api.get_content_type(),
                "Authorization": "Token " + api.get_token(),
            }
            domain = eval(domain) if domain else domain
            employees = (
                self.env["hr.employee"]
                .with_user(SUPERUSER_ID)
                .search(domain)
                .filtered(lambda e: e.x_studio_fingerprint_id)
            )

            check_in_vals_list = []

            try:
                data = self.fetch_and_process_attendance(
                    start_time, end_time, url, headers, page_size
                )
                employee_data_map = self.prepare_employee_data_map(
                    data=data, employees=employees
                )

                for employee_id in employee_data_map.keys():
                    employee_data = employee_data_map.get(
                        employee_id, create_punch_dict()
                    )
                    check_in_vals = self.process_check_in(
                        employee_id=employee_id, data=employee_data, days=days
                    )
                    check_in_vals_list.append(check_in_vals)

                # Create check-in records
                if check_in_vals_list:
                    self.env["hr.attendance"].with_context(from_zkt=True).create(filter_list(check_in_vals_list))

                # Process check-outs after all check-ins have been processed and saved
                check_out_vals_list = []
                for employee_id in employee_data_map.keys():
                    employee_data = employee_data_map.get(
                        employee_id, create_punch_dict()
                    )
                    check_in_time = (
                        employee_data["0"]["punch_time"].min()
                        if not employee_data["0"].empty
                        else None
                    )
                    check_out_vals = self.process_check_out(
                        employee_id=employee_id,
                        data=employee_data,
                        days=days,
                        check_in_time=check_in_time,
                    )
                    check_out_vals_list.append(check_out_vals)
                # Create check-out records
                if check_out_vals_list:
                    self.env["hr.attendance"].with_context(from_zkt=True).create(filter_list(check_out_vals_list))
            except Exception as err:
                _logger.error("%s" % err)
