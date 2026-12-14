{
    'name': 'Contract wage Management',
    'version': '20.0.1.0.0',
    'category': 'Contract wage Management',
    'summary': 'User Permission for contract wage',
    'description': 'The module is designed for contrct wage ',
    'author': "SME Intellect",
    'company': 'SME Intellect Co.,Ltd',
    'depends': ['base','cll_hr','hr_payroll'],
    'data': [
        'security/ir.access.csv',
        'security/cll_wage_restriction.xml',
        'views/res_config_settings.xml',
        # 'views/cll_wage_views.xml',
        'views/res_users_view.xml',
        'views/hr_employee_views.xml',

    ],
    'images': ['static/description/banner.jpg'],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False,
    'application': True,
}
