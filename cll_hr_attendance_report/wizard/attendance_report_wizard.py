

from odoo import api, fields, models
from odoo.tools.safe_eval import safe_eval


class AttendanceReportWizard(models.TransientModel):
    _name = "attendance.report.wizard"
    _description = "Attendance Report Wizard"


    report_type = fields.Selection(selection=[('employee', 'By Employee'),
                                              ('department', 'By Department'),
                                             ],
        string='Mode',required=True,default='department')

    employee_ids = fields.Many2many("hr.employee",  "Employees")
    department_ids = fields.Many2many("hr.department","Departments",)
    from_date = fields.Date(string="From Date" , required=True)
    to_date = fields.Date(string="To Date", required=True)
    company_id = fields.Many2one(comodel_name='res.company', default=lambda self: self.env.company,
                                 domain=lambda self: ([('id', 'in', self.env.companies.ids)]))


    def _prepare_attendance_report(self):
        return {
            "from_date": self.from_date ,
            "to_date": self.to_date ,
            "employee_ids": [(6, 0, self.employee_ids.ids)] or None,
            "department_ids": [(6, 0, self.department_ids.ids)] or None,
            "company_id": self.company_id.id,

        }

    def button_view(self):
        vals = {}
        filters = self._prepare_attendance_report()
        report = self.create(filters)
        # init view data
        self.env["hr.attendance.off.leave"].init_results(report)
        action = self.sudo().env.ref("cll_hr_attendance_report.action_attendance_off_leave")
        action['name'] = f"Attendance , Off and Leave  from {self.from_date} to {self.to_date} "
        action['target'] = 'main'
        vals = action.sudo().read()[0]
        context = vals.get("context", {})
        if context:
            context = safe_eval(context)
        context["filters"] = filters
        vals["context"] = context
        return vals