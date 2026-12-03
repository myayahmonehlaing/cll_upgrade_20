"""Inherit hr.employee to override attendance action change method"""

# pylint: disable=import-error,line-too-long,too-few-public-methods,consider-using-f-string
from odoo import _, models, fields, exceptions


class HrEmployee(models.Model):
    """Class to inherit the attendance action change method to add the context"""

    _inherit = "hr.employee"

    def _attendance_action_change(self, geo_information=None):
        """Check In/Check Out action
        Check In: create a new attendance record
        Check Out: modify check_out field of appropriate attendance record
        """
        self.ensure_one()
        action_date = fields.Datetime.now()
        if self.attendance_state != "checked_in":
            if geo_information:
                vals = {
                    "employee_id": self.id,
                    "check_in": action_date,
                    **{"in_%s" % key: geo_information[key] for key in geo_information},
                }
            else:
                vals = {
                    "employee_id": self.id,
                    "check_in": action_date,
                }
            return (
                self.env["hr.attendance"].with_context(from_systray=True).create(vals)
            )
        attendance = self.env["hr.attendance"].search(
            [("employee_id", "=", self.id), ("check_out", "=", False)], limit=1
        )
        if attendance:
            if geo_information:
                attendance.with_context(from_systray=True).write(
                    {
                        "check_out": action_date,
                        **{
                            "out_%s" % key: geo_information[key]
                            for key in geo_information
                        },
                    }
                )
            else:
                attendance.with_context(from_systray=True).write(
                    {"check_out": action_date}
                )
        else:
            raise exceptions.UserError(
                _(
                    "Cannot perform check out on %(empl_name)s, could not find corresponding check in. "
                    "Your attendances have probably been modified manually by human resources.",
                    empl_name=self.sudo().name,
                )
            )
        return attendance
