# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2023-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Mohamed Muzammil VP (odoo@cybrosys.com)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
############################################################################.
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import calendar
from dateutil.relativedelta import relativedelta
from datetime import date,datetime, timedelta

class HrEmployee(models.Model):
    """Inherit the model to add fields and methods"""

    _inherit = "hr.employee"

    late_check_in_count = fields.Integer(
        string="Late Check-In",
        compute="_compute_late_check_in_count",
        help="Count of employee's late checkin",
    )

    fingerprintid = fields.Char(string="Employee ID")
    spouse = fields.Boolean(string="Spouse Tax Pay")

    work_location_ids = fields.Many2many("hr.work.location", string="Locations")

    is_free_location = fields.Boolean(string="Is Free Location?")

    approver1_super_id = fields.Many2one(comodel_name='hr.employee', string="Level1 (Supervisior)")
    super_child_ids = fields.One2many(comodel_name='hr.employee', inverse_name='approver1_super_id')
    approver1_hod_id = fields.Many2one(comodel_name='hr.employee', string="Level1 (HOD)")
    hod_child_ids = fields.One2many(comodel_name='hr.employee', inverse_name='approver1_hod_id')
    approver2_hr_id = fields.Many2one(comodel_name='hr.employee', string="Level2 (HR)")
    hr_child_ids = fields.One2many(comodel_name='hr.employee', inverse_name='approver2_hr_id')
    age = fields.Integer(string="Age", compute='_compute_age')
    degree = fields.Char(string="Degree")
    university = fields.Char(string="University")
    diploma = fields.Char(string="Diploma")
    certificates = fields.Char(string="Certificate")
    service_years = fields.Char('Service Years', compute='_calculate_service')
    is_permanent = fields.Boolean(string="Permanent")
    employee_status = fields.Selection([
        ('permanent', 'Permanent'),
        ('probation ', 'Probation'),
    ],string="Employment Status")
    date_permanent = fields.Date(string="Confirm Date")
    share = fields.Boolean('Share')
    senior_id = fields.Many2one(comodel_name='hr.employee', string="Senior")
    is_mobile_allow = fields.Boolean('Allow Mobile', tracking=True)
    slip_ids = fields.One2many('hr.payslip', 'employee_id', string='Payslips', readonly=True, exportable=False)

    contract_number = fields.Char(string="Employment Contract Number")
    father_name = fields.Char(string="Father Name")
    race = fields.Char(string="Race")
    religion = fields.Char(string="Religion")
    blood_type = fields.Char(string="Blood Type")
    children_under_18 = fields.Char(string="Total Children")
    phd = fields.Char(string="PhD")
    master = fields.Char(string="Master")
    overseas_training = fields.Char(string="Overseas Training")
    id_card_issue_date = fields.Date(string="ID Card Issued Date")
    rfid_card_number = fields.Integer(string="RFID Card Number")
    sama_license_expired_date = fields.Date("SAMA License Expired Date")
    current_position_effective_date = fields.Date(string="Current Position Effective Date")
    current_department_effective_date = fields.Date(string="Current Department Effective Date")
    previous_position = fields.Char(string="Previous Position")
    previous_position_effective_date = fields.Date(string="Previous Position Effective Date")
    previous_department = fields.Char(string="Previous Department")
    previous_department_effective_date = fields.Date(string="Previous Department Effective Date")
    previous_position_and_department_effective_date = fields.Date(string="Previous Position & Department Effective Date")
    previous_business_unit = fields.Char(string="Previous Business Unit")
    current_business_unit_effective_date = fields.Date(string="Current Business Unit Effective Date")
    previous_job_company_name = fields.Char(string="Previous Job Company Name")
    previous_job_position = fields.Char(string="Previous Job Position")
    previous_job_experience_from = fields.Date(string="Previous Job Experience From")
    previous_job_experience_to = fields.Date(string="Previous Job Experience To")
    sama_license_number = fields.Char(string="SAMA License Number")

    house_hold_list = fields.Char(string="Household List")
    tha_kha_license_number = fields.Char(string="THA KHA License Number")
    tha_kha_license_expired_date = fields.Date(string="THA KHA License Expired Date")
    tha_na_license_number = fields.Char(string="THA NA License Number")
    tha_na_license_expired_date = fields.Date(string="THA NA License Expired Date")
    mmc_specialist_license_number = fields.Char(string="MMC (Specialist License) Number")
    mmc_specialist_license_expired_date = fields.Date(string="MMC (Specialist License) Expired Date")
    graduation_certificate_bachelor = fields.Char(string="Graduation certificate, (Bachelor)")
    graduation_certificate_diploma = fields.Char(string="Graduation certificate, (Diploma)")
    graduation_certificate_master = fields.Char(string="Graduation certificate, (Master)")
    graduation_certificate_phd = fields.Char(string="Graduation certificate, (PhD, DrMedSc)")
    mmc_certificate_registration = fields.Char(string="MMC certificate of registration")
    certificate_other = fields.Char(string="Certificate (other)")
    current_bls_certification = fields.Char(string="Current BLS certification")
    current_pals_certification = fields.Char(string="Current PALS certification")
    work_permit = fields.Char('Work Permit')
    has_work_permit = fields.Binary(string="Has Work Permit", groups="hr.group_hr_user")

    #move from contract
    calendar_type = fields.Selection(
        [
            ("clinical", "Roster"),
            ("standard", "Office"),
        ],
        default="clinical",
    )
    six_months_alert_date = fields.Date(
        string="6 Months Alert Date", compute="_compute_date"
    )
    one_year_alert_date = fields.Date(
        string="1 year Alert Date", compute="_compute_date"
    )
    default_overtime_hours = fields.Integer("Default Basic OT Hours")


    @api.constrains('is_mobile_allow')
    def _check_is_mobile_allow(self):
        user_limit = int(self.env['ir.config_parameter'].sudo().get_param('max_users', 0))
        if not user_limit:
            raise ValidationError(_('Please limit maximum mobile users in Configuration Setting'))
        elif user_limit and self.sudo().search_count(domain=[('is_mobile_allow', '=', True)]) > user_limit:
            raise ValidationError(_("Maximum user limit is reached to %s")%user_limit)

    @api.constrains('x_studio_fingerprint_id')
    def _check_fingerprint_id(self):
        for rec in self:
            if rec.x_studio_fingerprint_id and self.env['hr.employee'].search_count(
                    [('x_studio_fingerprint_id', '=', rec.x_studio_fingerprint_id)]) > 1:
                raise ValidationError(_('FingerPrint ID must be unique!'))

    def _calculate_service(self):
        for rec in self:
            if rec.contract_date_start:
                join_date = rec.contract_date_start
                today = datetime.today()

                start_date = datetime.strptime(str(join_date), '%Y-%m-%d')

                p_year = start_date.year
                p_month = start_date.month
                p_day = start_date.day

                today_year = today.year
                today_month = today.month
                today_day = today.day

                years = today_year - p_year
                month = today_month - p_month
                day = today_day - p_day

                if month < 0:
                    years -= 1
                    month += 12
                if day < 0:
                    if month > 0:
                        month -= 1
                    else:
                        years -= 1
                        month += 11
                    # r = calendar.monthrange(today_year, today_month - 1)[1]
                    # day += r
                    previous_month = today_month - 1 if today_month > 1 else 12
                    previous_year = today_year if today_month > 1 else today_year - 1
                    r = calendar.monthrange(previous_year, previous_month)[1]
                    day += r

                service_duration = f"{years} years, {month} months, {day} days"
            else:
                service_duration = "0 years, 0 months, 0 days"

            rec.service_years = service_duration

    @api.depends('birthday')
    def _compute_age(self):
        today = datetime.today()
        for move in self:
            if move.birthday:
                birthday = fields.Date.from_string(move.birthday)
                age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
                move.age = age
            else:
                move.age = 0
    def action_to_open_late_check_in_records(self):
        """
        :return: dictionary defining the action to open the late check-in
        records window.
        :rtype: dict
        """
        return {
            "name": _("Employee Late Check-in"),
            "domain": [("employee_id", "=", self.id)],
            "res_model": "hr.late.check.in",
            "type": "ir.actions.act_window",
            "view_mode": "list,form",
            "limit": 80,
        }

    def _compute_late_check_in_count(self):
        """Compute the late check-in count"""
        for rec in self:
            rec.late_check_in_count = self.env["hr.late.check.in"].search_count(
                [("employee_id", "=", rec.id)]
            )

    job_grd = fields.Many2one("hr.job.grade", string="Job Grade")

    @api.constrains('pin')
    def _check_pin(self):
        for record in self:
            if record.pin and not (record.pin.isdigit() or len(record.pin) != 4):
                raise ValidationError("PIN must be a 4-digit number.")


    @api.depends('name', 'company_id')
    def _compute_display_name(self):
        for employee in self.sudo():
            employee.display_name = f'{employee.name} ( {employee.company_id.name} )'

    @api.model
    def _cron_confirm_probation_employee(self):
        today = fields.Date.today()
        employees = self.sudo().search(
            [('employee_status', '=', 'probation '),
             ('x_studio_joined_date', '!=', False)])

        activity_type = self.env.ref('cll_hr.mail_activity_employee_permanent_alert')

        for employee in employees:
            confirm_date = employee.x_studio_joined_date + relativedelta(months=3)
            if confirm_date == today:
                employee.write(
                    {'employee_status':'permanent',
                     'date_permanent':confirm_date}
                )

                hr_user = employee.approver2_hr_id.user_id
                if hr_user:
                    self.env['mail.activity'].create({
                        'activity_type_id': activity_type.id,
                        'res_model_id': self.env['ir.model']._get_id('hr.employee'),
                        'res_id': employee.id,
                        'user_id': hr_user.id,
                        'summary': _('Employee Probation Completed'),
                        'note': _(
                            'Employee %s has completed the 3-month probation period on %s. \n'
                            'Employment status has been automatically updated to Permanent.'
                        ) % (
                                    employee.name,
                                    fields.Date.to_string(confirm_date),
                                ),
                        'date_deadline': today,
                    })

    @api.onchange(
        "contract_date_start",
    )
    def _compute_date(self):
        for rec in self:
            p_date = 0
            a_date = 0
            if rec.contract_date_start:
                p_date = rec.contract_date_start + relativedelta(months=+6)
                p_date -= timedelta(days=1)

                p_date = p_date.strftime("%Y-%m-%d")
                a_date = rec.contract_date_start + relativedelta(years=+1)
                a_date -= timedelta(days=1)
                a_date = a_date.strftime("%Y-%m-%d")
            rec.six_months_alert_date = p_date
            rec.one_year_alert_date = a_date

class JobGrade(models.Model):
    _name = "hr.job.grade"
    _description = "Job Grade"

    name = fields.Char(string="Job Grade Name")
    nab_amount = fields.Float(string="NAB Amount")
    nlb_amount = fields.Float(string="NLB Amount")
    non_absent = fields.Boolean(string="Non Absent")


