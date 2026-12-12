"""
Attendance Location Restriction for Odoo

This module extends the hr.attendance model to enforce location-based attendance policies.
Employees are only allowed to check in or out if their current GPS location is within the
permitted radius of at least one assigned work location. The distance is calculated using
the Haversine formula for geographic coordinates. If the user's location is missing or
outside all allowed ranges, attendance actions are blocked and a user-friendly error is shown.

Key Features:
    - Restricts attendance actions to within allowed office locations and radius.
    - Supports multiple work locations per employee.
    - Provides real-time validation and user alerts.
    - Optimized with short-circuit evaluation for performance.
"""

import logging

# pylint:disable=E0401,R1725,R1725,W0212,C0301
from math import atan2, cos, radians, sin, sqrt

import requests
from odoo import _, api, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class HrAttendance(models.Model):
    """
    Extends hr.attendance to restrict attendance actions based on employee location.

    Employees can only check in or out if their current GPS coordinates are within
    the allowed radius of at least one assigned work location.
    """

    _inherit = "hr.attendance"

    @api.model_create_multi
    def create(self, values_list):
        """
        Override the create method to validate employee location on attendance creation.

        Args:
            values (dict): Values for the new attendance record.

        Returns:
            recordset: The newly created attendance record.

        Raises:
            UserError: If the user's location is missing or outside the allowed range.
        """
        for values in values_list:
            if self.env.context.get("from_systray"):
                self._check_company_range(values)
        return super().create(values_list)

    def write(self, values):
        """
        Override the write method to validate employee location on attendance update.

        Args:
            values (dict): Updated values for the attendance record(s).

        Returns:
            bool: True if the write operation was successful.

        Raises:
            UserError: If the user's location is missing or outside the allowed range.
        """
        if self.env.context.get("from_systray"):
            self._check_company_range(values)
        return super().write(values)

    def _compute_distance(self, lat1, lon1, lat2, lon2):
        """
        Compute the distance in kilometers between two geographic coordinates
        using the Haversine formula.

        Args:
            lat1 (float): Latitude of the first point.
            lon1 (float): Longitude of the first point.
            lat2 (float): Latitude of the second point.
            lon2 (float): Longitude of the second point.

        Returns:
            float: Distance in kilometers.
        """

        # Convert latitude and longitude from degrees to radians
        lat1, lon1 = map(radians, [lat1, lon1])

        # Apply Haversine formula
        a = (
            sin((lat2 - lat1) / 2) ** 2
            + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
        )
        # Radius of the earth in kilometers * c
        distance = 6371.0 * (2 * atan2(sqrt(a), sqrt(1 - a)))
        return distance * 1000

    def looks_fake_gps(self, value: float, tolerance: float = 1e-6) -> bool:
        """Return True if GPS coordinate looks too rounded (likely fake)."""
        # Ensure value is a number
        try:
            value = float(value)
        except (ValueError, TypeError):
            return False
        return abs(value - round(value, 0)) < tolerance

    def _get_current_location(self, values):
        """Return (lat, lon) in radians with fake GPS validation."""
        is_check_in = not values.get("check_out", self.check_out) and bool(
            values.get("check_in", self.check_in)
        )

        lat, lon, mode = (
            (
                values.get("in_latitude", self.in_latitude),
                values.get("in_longitude", self.in_longitude),
                values.get("in_mode", self.in_mode),
            )
            if is_check_in
            else (
                values.get("out_latitude", self.out_latitude),
                values.get("out_longitude", self.out_longitude),
                values.get("out_mode", self.out_mode),
            )
        )

        if mode == "manual":
            return True

        if (not (lat and lon)) or self.looks_fake_gps(lat):
            raise UserError(_("Please allow location access to proceed."))

        # Reverse geocode to check country
        try:
            headers = {"User-Agent": "Odoo Attendance Module"}
            response = requests.get(
                f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&zoom=3&addressdetails=1",
                headers=headers,
                timeout=5,
            )
            response.raise_for_status()
            data = response.json()
            country_code = data.get("address", {}).get("country_code", "").upper()
            if country_code != "MM":
                raise UserError(_("Please allow location access to proceed."))

        except requests.RequestException as e:
            raise UserError(_("Could not verify location: %s") % e) from e

        return map(radians, [lat, lon])

    def _check_company_range(self, values):
        """
        Check if the employee's current location is within the allowed range of any assigned
        work location.
        Raises:
            UserError: If location information is missing or the user is outside all allowed ranges.
        """
        vals = values[0] if isinstance(values, list) else values

        employee_id = vals.get('employee_id')
        emp = (
            self.env["hr.employee"].browse(employee_id)
            or self.employee_id
        )

        if emp.is_free_location or not emp.work_location_ids:
            return True

        # Get current GPS position
        lat2, lon2 = self._get_current_location(vals)

        # Use any() to short-circuit when match is found
        in_range = any(
            self._compute_distance(
                loc.partner_latitude or 0.0, loc.partner_longitude or 0.0, lat2, lon2
            )
            <= loc.radius
            for loc in emp.work_location_ids
        )
        if not in_range:
            raise UserError(
                _(
                    "You are outside the allowed range of the company location. "
                    "Please ensure you are within the allowed radius."
                )
            )
        return True
