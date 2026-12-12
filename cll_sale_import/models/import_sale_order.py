from odoo import fields, models


class ImportSaleOrder(models.Model):
    _name = "import.sale.order"
    _description = "Helper model to store uploaded sale order files"

    file_data = fields.Many2one(comodel_name="ir.attachment", string="File")
    file_name = fields.Char(string="File Name")
