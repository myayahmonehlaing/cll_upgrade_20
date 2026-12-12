from odoo import api, fields, models, _, SUPERUSER_ID, Command
from datetime import date,datetime, timedelta
from dateutil.relativedelta import relativedelta


class HrContract(models.Model):
    """Inherit the model to add fields and methods"""

    _inherit = "hr.contract"

    calendar_type = fields.Selection(
        [
            ("clinical", "Roster"),
            ("standard", "Office"),
        ],
        default="clinical",
    )
    daily_allowance = fields.Monetary(string="Daily Allowance")
    profession_fee = fields.Monetary(string="Proficiency Fee")
    insurance_fees = fields.Monetary(string="Insurance Fees")

    six_months_alert_date = fields.Date(
        string="6 Months Alert Date", compute="_compute_date"
    )
    one_year_alert_date = fields.Date(
        string="1 year Alert Date", compute="_compute_date"
    )
    default_overtime_hours = fields.Integer("Default Basic OT Hours")



    # @api.model
    # def cron_leave_allocation(self):
    #     """Log an activity on internally stored lots whose alert_date has been reached.
    #
    #     No further activity will be generated on lots whose alert_date
    #     has already been reached (even if the alert_date is changed).
    #     """
    #     contracts = self.env['hr.contract'].search([
    #         ('service_date', '<=', fields.Date.today())])
    #     user_ids = self.env.ref("hr_payroll.group_hr_payroll_employee_manager").users.ids
    #
    #     for contract in contracts:
    #         for user_id in user_ids:
    #             employee_name = contract.employee_id.name
    #             contract.activity_schedule(
    #                 'cll_hr.mail_activity_leave_allocation_date_reached',
    #                 user_id=user_id or SUPERUSER_ID,
    #                 note=_("Annual leave allocation remainder for employee: %s") % employee_name
    #             )

    def _get_contract(self):
        return (
            self.env["hr.contract"]
            .search([])
            .filtered(lambda c: c.six_months_alert_date == fields.Date.today()),
            self.env["hr.contract"]
            .search([])
            .filtered(lambda a: a.one_year_alert_date == fields.Date.today()),
        )

    @api.model
    def cron_leave_allocation(self):
        """Log an activity on internally stored lots whose alert_date has been reached.

        No further activity will be generated on lots whose alert_date
        has already been reached (even if the alert_date is changed).
        """

        contracts, year_contracts = self._get_contract()
        if contracts:
            self.run_alert(contracts)
        if year_contracts:
            self.with_context(year_contracts=True).run_alert(year_contracts)

    def run_alert(self, contracts):
        user_ids = self.env.ref(
            "hr_payroll.group_hr_payroll_employee_manager"
        ).users.ids
        note_text = (
            "6 Months Services Alert Date for employee: %s"
            if not self.env.context.get("year_contracts")
            else "Annual leave allocation reminder for employee: %s"
        )
        for contract in contracts:
            for user_id in user_ids:
                employee_name = contract.employee_id.name
                contract.activity_schedule(
                    "gcc_hr.mail_activity_leave_allocation_date_reached",
                    user_id=user_id or SUPERUSER_ID,
                    note=_(note_text) % employee_name,
                )

    @api.onchange(
        "date_start",
    )
    def _compute_date(self):
        for rec in self:
            p_date = 0
            a_date = 0
            if rec.date_start:
                p_date = rec.date_start + relativedelta(months=+6)
                p_date -= timedelta(days=1)

                p_date = p_date.strftime("%Y-%m-%d")
                a_date = rec.date_start + relativedelta(years=+1)
                a_date -= timedelta(days=1)
                a_date = a_date.strftime("%Y-%m-%d")
            rec.six_months_alert_date = p_date
            rec.one_year_alert_date = a_date

    def _get_valid_leave_intervals(self, attendances, interval):
        self.ensure_one()
        return [interval]


    def write(self, vals):
        self = self.with_context(close_contract=False)
        res = super(HrContract, self).write(vals)
        return res

