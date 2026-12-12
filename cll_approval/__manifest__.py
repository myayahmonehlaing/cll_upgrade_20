# -*- coding: utf-8 -*-
{
    'name': "CLL Approval ",

    'summary': "CLL Approval  ",

    'description': """
       Approval
    """,

    'author': "SME Intellect",
    'website': "https://www.smeintellect.com",

    'category': 'Approvals',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['approvals','approvals_purchase','base'],

    # always loaded
    'data': [
        'security/security.xml',
        'views/approval_request_views.xml',
        'views/approval_requisition_line_views.xml',
        # 'views/stock_picking_view.xml',
        'views/approval_category_views.xml',
        'views/res_config_settings_views.xml',
        'security/ir.access.csv',
        'data/mail_message_subtype_data.xml'

    ],
    "license": "AGPL-3",
    "applications": True,
    "installable": True,
    "auto_install": False,
}
