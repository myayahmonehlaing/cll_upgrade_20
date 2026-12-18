# -*- coding: utf-8 -*-
{
    "name": "Approval for CLL HR module",
    "summary": "Implementation of approval step using Base Approval Rule set up",
    "description": """
Approval for CLL HR module customization for Leave, Approval Request and Duty Swap apprval
    """,
    "author": "SMEi, DUYK",
    "website": "https://www.smeintellect.com",
    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    "category": "Human Resources",
    "version": "0.1",
    # any module necessary for this one to work correctly
    "depends": ["base", "hr_holidays", "mail", "cll_hr", "cll_base_approval_rule"],
    # always loaded
    "data": [
        'security/security.xml',
        'security/ir.access.csv',
        "data/mail_activity_data.xml",
        "data/server_actions.xml",
        "views/duty_swap_views.xml",
        "views/overtime_request_views.xml",
        "views/attendance_request_views.xml",
        "views/hr_leave_views.xml",
        "views/hr_leave_type_views.xml",
        "views/duty_change_views.xml",


    ],
    # only loaded in demonstration mode
    "installable": True,
    "application": True,
    "auto_install": False,
    "license": "LGPL-3",
}
