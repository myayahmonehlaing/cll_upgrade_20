# -*- coding: utf-8 -*-
{
    'name': "CLL HR Payslip",

    'summary': "Payslip Report",

    'description': """
Report of CLL HR payslips
    """,

    'author': "SMEi, Wai Yan Kyaw",
    'website': "https://www.smeintellect.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Human Resources',
    'version': '20.0.0.0.1',

    # any module necessary for this one to work correctly
    'depends': ['base', 'hr_payroll', 'cll_hr'],

    # always loaded
    'data': [
        'security/ir.access.csv',
        'wizard/payslip_report_wizard_views.xml'
    ],
    # only loaded in demonstration mode
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': True,
}

