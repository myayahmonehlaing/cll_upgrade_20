# -*- coding: utf-8 -*-
{
    'name': "CLL Sale Import",

    'summary': "Import charm data",

    'description': """
Import data from Charm to Odoo
    """,

    'author': "SMEi, DUYK",
    'website': "https://www.smeintellect.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Sale',
    'version': '20.0.0.0.1',

    # any module necessary for this one to work correctly
    'depends': ['base', 'product_expiry', 'cll_account', 'cll_sale', 'cll_facility_prefix', 'cll_right_sale'],
    'external_dependencies': {
        'python': ['pydantic']
    },

    # always loaded
    'data': [
        'security/ir.access.csv',
        'views/import_sale_order_views.xml',
        'views/sale_order_views.xml',
        'views/account_move_views.xml',
        'views/account_analytic_plan_views.xml',
        'wizard/import_sale_order_wizard_views.xml'
    ],
    "license": "AGPL-3",
    "application": True,
    "installable": True,
    "auto_install": False
}

