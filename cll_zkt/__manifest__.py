# -*- coding: utf-8 -*-
################################################################################

{
    'name': "CLL ZKT HR Attendance Integration",
    'version': '20.0.0.0.1',
    'category': 'Hidden',
    'description': """
     Module for resource management.
    ===============================

    
        """,
    'author': "smei",
    'company': 'SME Intellect Co.,Ltd',
    'website': "https://www.smeintellect.com",
    'depends': ['cll_hr'],
    'data': [
        'security/ir.access.csv',
        'data/ir_cron_data.xml',
        'views/cll_zk_api_views.xml',
    ],

    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
