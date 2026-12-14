# -*- coding: utf-8 -*-

from odoo import models

class HrEmployee(models.Model):
    _name = "hr.employee"
    _inherit = ["hr.employee", "firebase.sync.mixin"]

# class HrLeaveType(models.Model):
#     _name = "hr.leave.type"
#     _inherit = ["hr.leave.type", "firebase.sync.mixin"]

# class HrEmployee(models.Model):
#     _name = "hr.employee"
#     _inherit = ["hr.employee", "firebase.sync.mixin"]

class HrLeaveAllocation(models.Model):
    _name = "hr.leave.allocation"
    _inherit = ["hr.leave.allocation", "firebase.sync.mixin"]

class HrLeaveReport(models.Model):
    _name = "hr.leave.report"
    _inherit = ["hr.leave.report", "firebase.sync.mixin"]

class HrLeave(models.Model):
    _name = "hr.leave"
    _inherit = ["hr.leave", "firebase.sync.mixin"]

# class ResourceCalendarAttendance(models.Model):
#     _name = "resource.calendar.attendance"
#     _inherit = ["resource.calendar.attendance", "firebase.sync.mixin"]

# class HrContract(models.Model):
#     _name = "hr.contract"
#     _inherit = ["hr.contract", "firebase.sync.mixin"]

class HrAttendanceRequest(models.Model):
    _name = "hr.attendance.request"
    _inherit = ["hr.attendance.request", "firebase.sync.mixin"]

class HrAttendanceType(models.Model):
    _name = "hr.attendance.type"
    _inherit = ["hr.attendance.type", "firebase.sync.mixin"]

class OvertimeRequest(models.Model):
    _name = "overtime.request"
    _inherit = ["overtime.request", "firebase.sync.mixin"]

class DutySwap(models.Model):
    _name = "duty.swap"
    _inherit = ["duty.swap", "firebase.sync.mixin"]

class WorkLocation(models.Model):
    _name = "hr.work.location"
    _inherit = ["hr.work.location", "firebase.sync.mixin"]

class HrAttendance(models.Model):
    _name = "hr.attendance"
    _inherit = ["hr.attendance", "firebase.sync.mixin"]
