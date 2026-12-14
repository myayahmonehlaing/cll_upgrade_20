{
    'name': 'Custom Product Bundle',
    'version': '1.0',
    'summary': 'Expand bundle products into components on Sales Order',
    'author': "SME Intellect",
    'category': 'Sales',
    'depends': ['sale', 'product'],
    'data': [
        'security/ir.access.csv',
        'views/product_views.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'application': False,
}