# -*- coding: utf-8 -*-
{
    'name': "Firebase Connector",

    'summary': "Firebase Connection for Odoo",

    'description': """
    Get Connection with Firebase for Odoo
    """,

    'author': "SMEi",
    'website': "https://www.smeintellect.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Firebase',
    'version': '20.0.0.0.1',

    # any module necessary for this one to work correctly
    'depends': ['base', 'hr_attendance'],
    'external_dependencies': {
            'python': ['firebase_admin']
        },
    # always loaded
    'data': [
        'data/config_parameter.xml',
        'security/ir.access.csv',
        'views/firebase_config_views.xml',
        'views/firebase_queue_views.xml',
        'views/firebase_log_views.xml',
        'views/res_config_settings_views.xml'
    ],
    # only loaded in demonstration mode
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',

}

