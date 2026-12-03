# -*- coding: utf-8 -*-
# pylint:disable=C0301,C0114,W0104
{
    "name": "Attendance Location Restriction",
    "summary": "Restricts attendance check-in/out to within allowed office locations and radius using GPS.",
    "description": """
        This module restricts attendance recording based on the user's current location.
        Employees can only check in or out if they are within the allowed radius of at least one assigned work location.
        The system uses the Haversine formula to calculate distances and raises an error if the user is outside all permitted ranges.
    """,
    "author": "SME Intellect",
    "website": "https://www.smeintellect.com",
    "category": "Human Resources/Attendance",
    "version": "20.0.0.0.1",
    "module_type": "official",
    "license": "AGPL-3",
    "images": ["static/description/icon.png"],
    "depends": ["base", "hr_attendance", "cll_hr"],
    "data": [],
    "demo": [],
}
