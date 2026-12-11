# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Inter Company Module for Purchase Orders and Invoices',
    'version': '20.0.0.0.1',
    'summary': 'Intercompany SO/PO/INV rules',
    'author': "SME Intellect",
    'category': 'Productivity',
    'description': ''' Module for synchronization of Documents between several companies. For example, this allow you to have a Sales Order created automatically when a Purchase Order is validated with another company of the system as vendor, and inversely.

    Supported documents  PO.is
''',
    'depends': [
        'sale_management',
        'purchase_stock',
        'sale_stock',
        'account_inter_company_rules',
        'cll_facility_prefix',
        'cll_right_sale'
    ],
    'data': [
        'security/ir.access.csv',
        # 'views/inter_company_po_view.xml',
        'views/res_config_settings_views.xml',
        'views/inter_center_facility_views.xml'
    ],
    'installable': True,
    'auto_install': True,
    'license': 'OEEL-1',
}
