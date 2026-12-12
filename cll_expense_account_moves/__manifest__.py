# -*- coding: utf-8 -*-
{
    'name': "Cll Expense - Receivable / Payable",

    'summary': """
        Account """,

    'description': """
       Expense - Receivable / Payable
    """,

    'author': "SME Intellect Co. Ltd",
    'website': "https://www.smeintellect.com/",
    'category': 'Expense',
    'version': '0.1',
    'depends': ['hr_expense', 'cll_facility_prefix', 'account', 'cll_expense_approval'],

    'data': [

        'security/ir.access.csv',
        # 'security/security.xml',
        'data/ir_sequence_data.xml',
        'views/res_partner_view.xml',
        'views/res_config_setting_view.xml',    
        'views/intercompany_debit_note_view.xml',
        'views/hr_expense_sheet_view.xml',
        'views/account_move_view.xml',

    ],
    'license': 'LGPL-3',
}
