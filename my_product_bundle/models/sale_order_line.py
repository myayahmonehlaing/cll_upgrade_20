from odoo import models, api

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        expanded_vals_list = []
        
        for vals in vals_list:
            product_id = vals.get('product_id')
            if product_id:
                product = self.env['product.product'].browse(product_id)
                
                if product.product_tmpl_id.is_bundle and product.product_tmpl_id.bundle_line_ids:
                    bundle_qty = vals.get('product_uom_qty', 1.0)
                    imported_price = vals.get('price_unit', 0.0)
                    
                    for line in product.product_tmpl_id.bundle_line_ids:
                        new_line_vals = vals.copy()
                        new_line_vals['product_id'] = line.product_id.id
                        new_line_vals['product_uom_qty'] = bundle_qty * line.qty
                        
                        # Dynamic Price Rules ထဲတွင် ဝင်လာသော ဈေးနှုန်းနှင့် ကိုက်ညီမှုရှိ/မရှိ ရှာဖွေခြင်း
                        mapping = product.product_tmpl_id.bundle_price_mapping_ids.filtered(
                            lambda m: m.total_price == imported_price and m.component_id.id == line.product_id.id
                        )
                        
                        if mapping:
                            # Rule တွေ့လျှင် Rule ထဲက ဈေးကို ယူမည်
                            new_line_vals['price_unit'] = mapping[0].allocated_price
                        else:
                            # Rule မတွေ့လျှင် Component တွင် သတ်မှတ်ထားသော မူလဈေး (Fixed Price) ကို ယူမည်
                            new_line_vals['price_unit'] = line.fixed_price
                        
                        new_line_vals.pop('name', None)
                        expanded_vals_list.append(new_line_vals)
                    continue 
            
            expanded_vals_list.append(vals)

        return super(SaleOrderLine, self).create(expanded_vals_list)