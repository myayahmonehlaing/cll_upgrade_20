# -*- coding: utf-8 -*-
from abc import ABC, abstractmethod
from odoo import exceptions, _

class CalendarStrategy(ABC):
    @abstractmethod
    def compute_dates(self, request):
        pass

class StandardCalendarStrategy(CalendarStrategy):
    def compute_dates(self, request):
        attendance_from, attendance_to = request._get_office_attendances(
            request.request_date,
            request.request_date,
        )
        hour_from = attendance_from.hour_from
        hour_to = attendance_to.hour_to

        if hour_from and hour_to:
            date_from = request._to_utc(
                request.request_date, hour_from, request.employee_id or request
            )
            date_to = request._to_utc(
                request.request_date, hour_to, request.employee_id or request
            )
            return date_from, date_to
        return False, False

class ClinicalCalendarStrategy(CalendarStrategy):
    def compute_dates(self, request):
        attendance_from, attendance_to = request._get_shift_attendances(
            request.request_date,
            request.request_date,
        )
        hour_from = min(attendance_from.mapped('hour_from'))
        hour_to = max(attendance_to.mapped('hour_to'))

        if hour_from and hour_to:
            date_from = request._to_utc(
                request.request_date, hour_from, request.employee_id or request
            )
            date_to = request._to_utc(
                request.request_date, hour_to, request.employee_id or request
            )
            return date_from, date_to
        return False, False

class PlanningStrategy(CalendarStrategy):
    def compute_dates(self, request):
        planning_slots = request.get_planning(
            request_date_from=request.request_date,
            request_date_to=request.request_date,
            employee_id=request.employee_id.resource_id.id,
        )

        if not planning_slots:
            raise exceptions.ValidationError(
                _(
                    "There is no planning schedule for %(empl_name)s,on %(date)s.",
                    empl_name=request.employee_id.name,
                    date=request.request_date,
                )
            )
        
        date_from = min(planning_slots.mapped('start_datetime'))
        date_to = max(planning_slots.mapped('end_datetime'))
        return date_from, date_to

class DateComputationContext:
    def __init__(self, strategy: CalendarStrategy):
        self._strategy = strategy

    def set_strategy(self, strategy: CalendarStrategy):
        self._strategy = strategy

    def compute_dates(self, request):
        return self._strategy.compute_dates(request)
