# -*- coding: utf-8 -*-
{
    'name': "CLL HR Attendance Report",

    'summary': "Attendance Report",

    'description': """
        Report of CLL HR Attendance
    """,

    'author': "SMEi",
    'website': "https://www.smeintellect.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Human Resources',
    'version': '20.0.1.0.0',

    # any module necessary for this one to work correctly
    'depends': ['base','cll_hr', 'hr_attendance','planning','hr_holidays'],

    # always loaded
    'data': [
        'security/ir.access.csv',
        'wizard/attendance_report_wizard_views.xml',
        'views/hr_attendance_off_leave_view.xml'
    ],
    # only loaded in demonstration mode
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': True,
}

