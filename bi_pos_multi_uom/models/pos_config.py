# -*- coding: utf-8 -*-
# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from itertools import groupby
from odoo import models, fields, api


class PosConfig(models.Model):
    _inherit = 'pos.config'

    product_multi_uom = fields.Boolean(string="Product Multi UOM")


class PosOrder(models.Model):
    _inherit = 'pos.order'

    uom = fields.Boolean(string="uom", related='config_id.product_multi_uom', readonly=True)

    @api.model
    def _get_invoice_lines_values(self, line_values, pos_order_line, move_type):
        res = super(PosOrder, self)._get_invoice_lines_values(line_values, pos_order_line, move_type)
        if pos_order_line.custom_qty and pos_order_line.custom_uom_id and pos_order_line.custom_uom_id != 'Units':
            if pos_order_line.second_uom_id:
                price_unit = pos_order_line.price_subtotal / pos_order_line.custom_qty if pos_order_line.custom_qty else 0.0
                res.update({
                    'uom_id': pos_order_line.second_uom_id.id,
                    'quantity': pos_order_line.custom_qty,
                    'price_unit': price_unit,
                })
        return res


class PosOrderLine(models.Model):
    _inherit = 'pos.order.line'

    uom_id = fields.Many2one('uom.uom', string="Unit Of Measure")
    custom_uom_id = fields.Char(string =" Units of Measure")
    second_uom_id = fields.Many2one('uom.uom',compute='_compute_second_uom_id', store=True)
    custom_uom_number_id = fields.Char(string =" ggg")
    custom_qty = fields.Float()

    @api.depends('custom_uom_id')
    def _compute_second_uom_id(self):
        for rec in self:
            if rec.custom_uom_id:
                rec.second_uom_id = rec.product_id.uom_id.id
            else:
                rec.second_uom_id = False

    @api.model
    def _load_pos_data_fields(self, config_id):
        params = super()._load_pos_data_fields(config_id)
        params += ['uom_id','custom_uom_id','custom_qty','custom_uom_number_id']
        return params

    def _order_line_fields(self, line, session_id=None):
        result = super()._order_line_fields(line, session_id)
        vals = result[2]
        if vals.get('uom_id', False):
            vals['uom_id'] = vals['uom_id']
        return result

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            try:
                if vals.get('uom_id'):
                    vals['uom_id'] = vals.get('uom_id')
                if vals.get('custom_uom_id') and vals.get('product_id'):
                    product = self.env['product.product'].browse(vals['product_id'])
                    uom = self.env['uom.uom'].sudo().search([('id','=',vals.get('custom_uom_number_id'))])
                    if uom:
                        vals['custom_qty'] = uom._compute_quantity(vals['qty'], product.uom_id)
                    else:
                        vals['custom_qty'] = vals['qty']
                else:
                    vals['custom_qty'] = vals['qty']
            except Exception:
                vals['uom_id'] = vals.get('uom_id') or None
                pass
        res = super(PosOrderLine, self).create(vals_list)
        return res

    
class ProductProduct(models.Model):
    _inherit = 'product.product'

    product_uom_ids = fields.One2many('product.template.uom.line', 'product_uom_line_id', string="discard Lines")
    point_of_sale_uom = fields.Boolean(string="Point Of Sale UOM")

    @api.model
    def _load_pos_data_fields(self, config):
        params = super()._load_pos_data_fields(config)
        params += ['point_of_sale_uom', 'product_uom_ids']
        return params


class ProductTemplateUomLine(models.Model):
    _name = 'product.template.uom.line'
    _description = "Point of Sale Product UOM"
    _inherit = ['pos.load.mixin']

    product_uom_line_id = fields.Many2one('product.product', string="Product UOM")
    unit_of_measure_id = fields.Many2one('uom.uom', string="Unit Of Measure")
    sale_price = fields.Float(string="Sale Price")
    custom_id=fields.Many2one(related="product_uom_line_id.uom_id",string="category select")

    @api.model
    def _load_pos_data_domain(self, data):
        return []

    @api.model
    def _load_pos_data_fields(self, config):
        params = [
            'product_uom_line_id', 'unit_of_measure_id', 'sale_price' ,'custom_id',
        ]
        return params

    @api.model
    def _load_pos_data_search_read(self, data, config):
        read_records = self.search([])
        read_data = read_records.read(self._load_pos_data_fields(config))
        for rec in read_data:
            if rec.get('product_uom_line_id'):
                rec['product_uom_line_id'] = rec['product_uom_line_id'][0]
            if rec.get('unit_of_measure_id'):
                rec['unit_of_measure_id'] = rec['unit_of_measure_id'][0]
            if rec.get('custom_id'):
                rec['custom_id'] = rec['custom_id'][0]
        return read_data


class POSSession(models.Model):
    _inherit = 'pos.session'

    def _loader_params_product_product(self):
        result = super()._loader_params_product_product()
        result['search_params']['fields'].append('product_uom_ids')
        result['search_params']['fields'].append('point_of_sale_uom')
        return result

    @api.model
    def _load_pos_data_models(self, config):
        pos_data_models = super()._load_pos_data_models(config)
        pos_data_models += ['product.template.uom.line']
        return pos_data_models

class PosPicking(models.Model):
    _inherit = 'stock.picking'

    def _create_move_from_pos_order_lines(self, lines):
        self.ensure_one()

        def get_grouping_key(line):
            return (line.product_id.id, tuple(sorted(line.attribute_value_ids.ids)))

        lines_by_product_and_attrs = groupby(sorted(lines, key=get_grouping_key), key=get_grouping_key)
        move_vals = []
        for _product, olines in lines_by_product_and_attrs:
            order_lines = self.env['pos.order.line'].concat(*olines)
            move_vals.append(self._prepare_stock_move_vals(order_lines[0], order_lines))
        moves = self.env['stock.move'].create(move_vals)
        confirmed_moves = moves._action_confirm()
        confirmed_moves._add_mls_related_to_order(lines, are_qties_done=True)
        confirmed_moves.picked = True
        self._link_owner_on_return_picking(lines)

    def _prepare_stock_move_vals(self, first_line, order_lines):
        total_qty = 0.0
        for line in order_lines:
            if line.custom_qty:
                total_qty += abs(line.custom_qty)
            else:
                total_qty += abs(line.qty)

        return {
            'uom_id': first_line.product_id.uom_id.id,
            'picking_id': self.id,
            'picking_type_id': self.picking_type_id.id,
            'product_id': first_line.product_id.id,
            'product_uom_qty': total_qty,   
            'location_id': self.location_id.id,
            'location_dest_id': self.location_dest_id.id,
            'company_id': self.company_id.id,
            'never_product_template_attribute_value_ids':
                first_line.attribute_value_ids.filtered(
                    lambda a: a.attribute_id.create_variant == 'no_variant'
                ),
        }


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _add_mls_related_to_order(self, related_order_lines, are_qties_done=True):
        lines_data = self._prepare_lines_data_dict(related_order_lines)
        moves_to_assign = self.filtered(lambda m: m.product_id.id not in lines_data or m.product_id.tracking == 'none'
                                                  or (not m.picking_type_id.use_existing_lots and not m.picking_type_id.use_create_lots))

        for move in moves_to_assign:
            move.quantity = move.product_uom_qty

        moves_remaining = self - moves_to_assign
        existing_lots = moves_remaining._create_production_lots_for_pos_order(related_order_lines)
        move_lines_to_create = []
        if are_qties_done:
            for move in moves_remaining:
                move.move_line_ids.unlink()
                for line in lines_data[move.product_id.id]['order_lines']:
                    for lot in line.pack_lot_ids.filtered(lambda l: l.lot_name):
                        qty = 1 if line.product_id.tracking == 'serial' else abs(line.custom_qty)
                        if existing_lots:
                            existing_lot = existing_lots.filtered_domain([('product_id', '=', line.product_id.id), ('name', '=', lot.lot_name)])
                            quants = self.env['stock.quant']
                            if existing_lot:
                                quants = self.env['stock.quant'].search(
                                    [('lot_id', '=', existing_lot.id), ('quantity', '>', '0.0'), ('location_id', 'child_of', move.location_id.id)],
                                    order='id desc',
                                )
                            qty_left_to_assign = qty
                            for quant in quants:
                                if qty_left_to_assign <= 0:
                                    break
                                qty_chg = min(qty_left_to_assign, quant.quantity)
                                ml_vals = dict(move._prepare_move_line_vals(qty_chg))
                                qty_left_to_assign -= qty_chg
                                ml_vals.update({
                                    'quant_id': quant.id,
                                })
                                move_lines_to_create.append(ml_vals)
                            if qty_left_to_assign > 0:
                                ml_vals = dict(move._prepare_move_line_vals(qty_left_to_assign))
                                ml_vals.update({
                                    'lot_name': existing_lot.name,
                                    'lot_id': existing_lot.id,
                                })
                                move_lines_to_create.append(ml_vals)
                        else:
                            ml_vals = dict(move._prepare_move_line_vals(qty))
                            ml_vals.update({'lot_name': lot.lot_name})
                            move_lines_to_create.append(ml_vals)

            self.env['stock.move.line'].create(move_lines_to_create)
        else:
            for move in moves_remaining:
                for line in lines_data[move.product_id.id]['order_lines']:
                    for lot in line.pack_lot_ids.filtered(lambda l: l.lot_name):
                        qty = 1 if line.product_id.tracking == 'serial' else abs(line.custom_qty)
                        if existing_lots:
                            existing_lot = existing_lots.filtered_domain([('product_id', '=', line.product_id.id), ('name', '=', lot.lot_name)])
                            if existing_lot:
                                move._update_reserved_quantity(qty, move.location_id, lot_id=existing_lot)
                                continue
        return True



