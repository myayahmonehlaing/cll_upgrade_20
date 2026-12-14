# -*- coding: utf-8 -*-
{
    'name': "CLL Firebase Models",

    'summary': "Syned models to Firebase for CLL",

    'description': """
Models that have to be synced in Real Time for CLL
    """,

    'author': "SMEi",
    'website': "https://www.smeintellect.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Firebase',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base', 'firebase_sync_mixin', 'hr', 'hr_attendance', 'cll_hr', ],

    # always loaded
    'data': [
        'data/firebase_sync_configs.xml',
        'data/ir_cron_data.xml'
    ],
    # only loaded in demonstration mode
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}

