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
from odoo import fields, models, _


class HrEmployees(models.Model):
    """Inherit the model to add fields and functions"""

    _inherit = "hr.employee.public"



    fingerprintid = fields.Char(string="Employee ID")
    spouse = fields.Boolean(string="Spouse Tax Pay")
    is_free_location = fields.Boolean(string="Is Free Location?")

    approver1_super_id = fields.Many2one(comodel_name='hr.employee', string="Level1 (Supervisior)")
    approver1_hod_id = fields.Many2one(comodel_name='hr.employee', string="Level1 (HOD)")
    approver2_hr_id = fields.Many2one(comodel_name='hr.employee', string="Level2 (HR)")
    age = fields.Integer(string="Age", compute='_compute_age')
    degree = fields.Char(string="Degree")
    university = fields.Char(string="University")
    diploma = fields.Char(string="Diploma")
    certificates = fields.Char(string="Certificate")
    is_permanent = fields.Boolean(string="Permanent")
    employee_status = fields.Selection([
        ('permanent', 'Permanent'),
        ('probation ', 'Probation'),
    ],string="Employment Status")
    date_permanent = fields.Date(string="Confirm Date")
    share = fields.Boolean('Share')
    job_grd = fields.Many2one("hr.job.grade", string="Job Grade")

    is_mobile_allow = fields.Boolean('Allow Mobile')
    senior_id = fields.Many2one(comodel_name='hr.employee', string="Senior")

    contract_number = fields.Char(string="Employment Contract Number")
    father_name = fields.Char(string="Father Name")
    race = fields.Char(string="Race")
    religion = fields.Char(string="Religion")
    blood_type = fields.Char(string="Blood Type")
    children_under_18 = fields.Integer(string="Children Under 18 Who Attending School or Collage")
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

    # def action_to_open_late_check_in_records(self):
    #     """
    #     :return: dictionary defining the action to open the late check-in
    #     records window.
    #     :rtype: dict
    #     """
    #     return {
    #         "name": _("Employee Late Check-in"),
    #         "domain": [("employee_id", "=", self.id)],
    #         "res_model": "hr.late.check.in",
    #         "type": "ir.actions.act_window",
    #         "view_mode": "list,form",
    #         "limit": 80,
    #     }

    # def _compute_late_check_in_count(self):
    #     """Compute the late check-in count"""
    #     for rec in self:
    #         rec.late_check_in_count = self.env["hr.late.check.in"].search_count(
    #             [("employee_id", "=", rec.id)]
    #         )
