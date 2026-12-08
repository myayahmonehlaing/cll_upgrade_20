# pylint: disable=E0402,C0301,R0903,E0401
# -*- coding: utf-8 -*-
"""
This file is part of SME intellect Odoo Apps.
Copyright (C) 2023 SME intellect (<https://www.smeintellect.com>).
This program is free software: you can redistribute it and/or modify it under the terms of the GNU
Lesser General Public License as published by the Free Software Foundation, either version 3 of the
License, or (at your option) any later version.
"""

from datetime import date
from typing import Optional

from pydantic import BaseModel


class ZktAttendanceRecord(BaseModel):
    """Schema for ZKT Attendance Record"""

    emp_code: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    nick_name: Optional[str] = None
    gender: Optional[str] = None  # "male", "female", "other"

    dept_code: Optional[str] = None
    dept_name: Optional[str] = None

    position_code: Optional[str] = None
    position_name: Optional[str] = None

    company_code: Optional[str] = None
    company_name: Optional[str] = None

    att_date: date  # keep as str, e.g., "2025-08-07"
    weekday: Optional[str] = None

    first_punch: Optional[str] = None  # e.g., "04:31"
    last_punch: Optional[str] = None  # e.g., "14:40"
    total_time: Optional[str] = None  # e.g., "10:09"
