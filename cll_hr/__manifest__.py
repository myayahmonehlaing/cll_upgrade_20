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
{
    'name': 'Cll HR Management',
    'version': '20.0.1.0.0',
    'category': 'Human Resources',
    'summary': 'Employee Late Check-in module for tracking and managing late '
               'check-ins of employees and may deduct salary from payslip',
    'description': 'The module is designed for meticulous tracking and '
                   'management of employee punctuality. It enables '
                   'organizations to monitor late check-ins efficiently, '
                   'offering insights into tardiness patterns. With a '
                   'user-friendly interface, it provides a comprehensive '
                   'overview of individual employee records, facilitating '
                   'timely interventions. This module contributes to fostering'
                   ' a punctual and efficient work environment.',
    'author': "SME Intellect",
    'company': 'SME Intellect Co.,Ltd',
    'depends': ['base','hr','hr_attendance','hr_payroll','hr_holidays', 'hr_work_entry', 'resource',
                'web_map', 'base_geolocalize','hr_expense','planning','web_gantt',
                'project','knowledge','maintenance'],
    'data': [
        'security/cll_hr_security.xml',
        # 'security/hr_attendance_request_security.xml',
        # 'security/duty_swap_security.xml',
        # 'security/overtime_request_security.xml',
        'security/ir.access.csv',
        'data/hr_work_entry_data.xml',
        'data/ir_cron_data.xml',
        'data/mail_activity.xml',
        'data/cll_hr_payroll_data.xml',
        'data/job_grade_data.xml',
        'data/ir_config_parameter.xml',
        'views/res_config_settings_views.xml',
        'views/hr_attendance_views.xml',
        'wizard/late_checkin_refuse_reason_view.xml',
        'views/hr_employee_views.xml',
        'views/hr_attendance_request_view.xml',
        'views/late_check_in_views.xml',
        'views/hr_attendance_type_view.xml',
        'views/hr_work_location_views.xml',
        # 'views/hr_contract_views.xml',
        'views/overtime_request_views.xml',
        'views/duty_swap_views.xml',
        'views/hr_leave_views.xml',
        'views/planning_views.xml',
        'views/report_payslip_template.xml',
        'views/hr_payslip_views.xml',
        'views/hr_payslip_run_views.xml',
        'views/menu_items.xml',
        'views/duty_change_views.xml'
    ],
    'assets': {
        'web.assets_backend': [
            # 'cll_hr/static/src/**/*',
        ]
    },
    'images': ['static/description/banner.jpg'],
    'license': 'LGPL-3',
    'installable': True,
    'auto_install': False,
    'application': True,
}
