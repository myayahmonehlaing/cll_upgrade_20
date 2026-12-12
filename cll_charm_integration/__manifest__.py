{
    "name": "CLL Charm Integration",
    "summary": "Real-time webhook integration with CharmHealth EHR",
    "description": """
Real-time synchronization of CharmHealth invoices to Odoo.
        Features:
        - Webhook endpoint for real-time invoice events
        - Strategy pattern for validation and creation
        - Sale center support for product mapping
        - Warehouse mapping from sale center
        - Multi-company support
        - Automatic retry mechanism
        - Payment integration    """,
    "author": "SMEi, DUYK",
    "website": "https://www.smeintellect.com",
    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    "category": "Human Resources",
    "version": "20.0.0.0.1",
    # any module necessary for this one to work correctly
    "depends": [
        "base",
        "sale",
        "account",
        "queue_job_cron",
        "queue_job_cron_jobrunner",
        "cll_facility_prefix",
        "cll_sale",
        "cll_stock",
    ],
    # always loaded
    "data": [
        "security/security.xml",
        "security/ir.access.csv",
        "data/ir_cron_data.xml",
        "views/res_config_settings_views.xml",
        "views/charm_webhook_views.xml",
        "views/charm_oauth_token_views.xml",
        "views/res_facility_views.xml",
        # "wizards/charm_credit_note_wizard.xml"
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}

