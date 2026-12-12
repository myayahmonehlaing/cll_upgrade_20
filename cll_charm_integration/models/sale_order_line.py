# models/sale_order_line.py
from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    # CharmHealth Integration Fields
    charm_item_id = fields.Char(
        string="Charm Item ID", index=True, help="Original item ID from CharmHealth"
    )

    charm_item_type = fields.Char(
        string="Charm Item Type",
        help="Item type from CharmHealth (Procedure, Product, Lab, etc.)",
    )

    charm_code_number = fields.Char(
        string="Charm Code Number", help="Code number from CharmHealth"
    )

    charm_item_name = fields.Char(
        string="Charm Item Name", help="Original item name from CharmHealth"
    )

    expired_date = fields.Date(string="Expiry Date", help="Expiry date of the product")
