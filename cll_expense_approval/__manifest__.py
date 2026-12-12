# -*- coding: utf-8 -*-
{
    "name": "Cll Expense approval",
    "summary": """
        Expense Approval""",
    "description": """
        Expense Approval
    """,
    "author": "SME Intellect Co. Ltd",
    "website": "https://www.smeintellect.com/",
    "category": "HR Expense",
    "version": "0.1",
    "depends": ["hr_expense","mail_tracking","cll_hr_visiting_doctor", "cll_base_approval_rule","cll_facility_prefix"],
    "data": [
        # "security/security.xml",
        "views/hr_expense_view.xml",
        "views/hr_expense_sheet_views.xml",
        "views/res_config_setting_view.xml",
        "data/mail_activity_data.xml",
        'security/ir.access.csv',

    ],
    'assets': {
        'web.assets_backend': [
            'cll_expense_approval/static/src/css/custom_style.css',
        ],
    },
    "license": "LGPL-3",
}
