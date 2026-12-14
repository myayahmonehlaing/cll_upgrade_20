from odoo import models, fields

class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_bundle = fields.Boolean(string='Is a Bundle', default=False)
    bundle_line_ids = fields.One2many('product.bundle.line', 'bundle_id', string='Bundle Components')
    # Dynamic Price အတွက် Field အသစ်
    bundle_price_mapping_ids = fields.One2many('product.bundle.price.mapping', 'bundle_id', string='Price Rules')

class ProductBundleLine(models.Model):
    _name = 'product.bundle.line'
    _description = 'Product Bundle Line'

    bundle_id = fields.Many2one('product.template', string='Bundle', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Component Product', required=True)
    qty = fields.Float(string='Quantity', default=1.0, required=True)
    fixed_price = fields.Float(string='Default Fixed Price', default=0.0)

# ဈေးနှုန်းခွဲဝေမှု စည်းမျဉ်းများ သိမ်းရန် Model အသစ်
class ProductBundlePriceMapping(models.Model):
    _name = 'product.bundle.price.mapping'
    _description = 'Bundle Price Mapping'

    bundle_id = fields.Many2one('product.template', string='Bundle', required=True, ondelete='cascade')
    total_price = fields.Float(string='Imported Total Price (Charge)', required=True)
    component_id = fields.Many2one('product.product', string='Component Product', required=True)
    allocated_price = fields.Float(string='Allocated Unit Price', required=True)