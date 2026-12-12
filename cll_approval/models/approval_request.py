# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, SUPERUSER_ID, _
from odoo.exceptions import ValidationError, UserError
from odoo.fields import Command
from odoo.tools.misc import clean_context
from odoo.tools import frozendict, format_date, float_compare
from collections import defaultdict


class ApprovalRequest(models.Model):
    _inherit = 'approval.request'
    _order = 'name desc'

    to_purchase = fields.Boolean(string="To Purchase", compute="_compute_to_purchase", store=True)
    request_status = fields.Selection(
        selection_add=[('rfq', 'RFQ Create'), ('transfer', 'Transfer Create'), ('close', 'Closed'), ('refused',)])
    requisition_line_ids = fields.One2many('approval.requisition.line', 'approval_request_id', check_company=True)

    # Item Requisition start
    to_transfer = fields.Boolean(string="To Transfer", compute="_compute_to_transfer", store=True)
    src_warehouse_id = fields.Many2one("stock.warehouse", "Source Warehouse",
                                       default=lambda self: self.env.company.approval_warehouse_id)
    dest_warehouse_id = fields.Many2one("stock.warehouse", "Warehouse")
    delivery_address = fields.Text("Delivery Address")
    picking_count = fields.Integer(compute='_compute_picking_count')
    desired_arrival_date = fields.Date()
    approval_type = fields.Selection(related="category_id.approval_type")

    @api.onchange("dest_warehouse_id")
    def _onchange_dest_warehouse_id(self):
        if self.dest_warehouse_id and self.dest_warehouse_id.partner_id:
            partner = self.dest_warehouse_id.partner_id
            # Build address
            address = ", ".join(filter(None, [
                partner.street,
                partner.street2,
                partner.city,
                partner.state_id.name if partner.state_id else "",
                partner.zip,
                partner.country_id.name if partner.country_id else ""
            ]))
            self.delivery_address = address
        else:
            self.delivery_address = ''

    @api.depends('requisition_line_ids.stock_move_ids')
    def _compute_picking_count(self):
        for request in self:
            picking = request.requisition_line_ids.stock_move_ids.picking_id
            request.picking_count = len(picking)

    def _prepare_picking(self):
        picking_type_id = self.env['stock.picking.type'].search([('code', '=', 'internal'),
                                                                 ('warehouse_id', '=', self.src_warehouse_id.id)])
        return {
            'picking_type_id': picking_type_id.id,
            'partner_id': self.request_owner_id.partner_id.id,
            'user_id': False,
            'create_date': fields.Date.today(),
            'origin': self.name,
            'location_dest_id': self.dest_warehouse_id.lot_stock_id.id,
            'location_id': picking_type_id.default_location_src_id.id,
            'company_id': self.company_id.id,
            'state': 'draft',
            'name': picking_type_id.sequence_id.next_by_id()
        }

    def _create_picking(self):
        StockPicking = self.env['stock.picking']
        for request in self.filtered(lambda rq: rq.request_status in ('approved','transfer','close')
                                                and rq.approval_type == 'requisition'):
            if any(product.type in ['product', 'consu'] for product in request.requisition_line_ids.product_id):
                request = request.with_company(request.company_id)
                res = request._prepare_picking()

                picking = StockPicking.with_user(SUPERUSER_ID).create(res)
                moves = request.requisition_line_ids._create_stock_moves(picking)
                # moves = moves.filtered(lambda x: x.state not in ('done', 'cancel'))._action_confirm()
                # # moves._action_assign()

    def action_create_transfer(self):
        self._create_picking()
        self.request_status = 'transfer'

    def action_open_transfers(self):
        """ Return the list of purchase orders the approval request created or
        affected in quantity. """
        self.ensure_one()
        transfer_ids = self.requisition_line_ids.stock_move_ids.picking_id.ids
        domain = [('id', 'in', transfer_ids)]
        action = {
            'name': _('Internal Transfer'),
            'view_type': 'list',
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'type': 'ir.actions.act_window',
            'context': {'move_create': False},  # avoid 'default_name' context key propagation
            'domain': domain,
        }
        return action

    @api.depends('requisition_line_ids.qty_to_transfer')
    def _compute_to_transfer(self):
        for approval in self:
            approval.to_transfer = any(line.qty_to_transfer > 0 for line in approval.requisition_line_ids)

    # Item Requisition end

    @api.depends('product_line_ids.qty_to_purchase')
    def _compute_to_purchase(self):
        for approval in self:
            approval.to_purchase = any(line.qty_to_purchase > 0 for line in approval.product_line_ids)

    def action_create_rfq(self):
        self.request_status = 'rfq'

    def action_approval_close(self):
        self.request_status = 'close'

    def _get_purchase_order_values(self):
        """ Get some values used to create a purchase order.
        Called in approval.request `action_create_purchase_orders`.

        :param vendor: a res.partner record
        :return: dict of values
        """
        self.ensure_one()

        vals = {
            'origin': self.name,
            'partner_id': self.company_id.vendor_id.id,
            'facility_id': self.facility_id.id,
            'company_id': self.company_id.id,
            'payment_term_id': self.company_id.vendor_id.property_supplier_payment_term_id.id,
            'fiscal_position_id': self.env['account.fiscal.position']._get_fiscal_position(
                self.company_id.vendor_id).id,
            'attachment_ids': [(6, 0, self.env['ir.attachment'].search(
                [('res_model', '=', 'approval.request'), ('res_id', 'in', self.ids)]).ids)],
        }

        return vals

    def action_create_purchase_orders(self):
        """ Create and/or modifier Purchase Orders. """

        self.ensure_one()
        if any(line.qty_to_purchase > 0 for line in self.product_line_ids):
            po_vals = self._get_purchase_order_values()
            purchase_order = self.env['purchase.order'].create(po_vals)
        for line in self.product_line_ids:
            if line.qty_to_purchase > 0:
                po_line_vals = self.env['purchase.order.line']._prepare_purchase_order_line(
                    line.product_id,
                    line.qty_to_purchase,  # yahmone@smeintellect.com
                    line.product_uom_id,
                    line.company_id,
                    line.seller_id.partner_id,
                    purchase_order,
                )
                po_line_vals['approval_product_line_ids'] = [Command.link(line.id)]  # yahmone@smeintellect.com
                po_line_vals['name'] = line.description  # yahmone@smeintellect.com
                new_po_line = self.env['purchase.order.line'].create(po_line_vals)
                line.purchase_order_line_id = new_po_line.id
                purchase_order.order_line = [(4, new_po_line.id)]

    @api.depends('product_line_ids.purchase_order_line_id', 'product_line_ids.purchase_order_line_ids')
    def _compute_purchase_order_count(self):
        for request in self:
            purchases = (
                    request.product_line_ids.purchase_order_line_id.order_id | request.product_line_ids.purchase_order_line_ids.order_id)
            request.purchase_order_count = len(purchases)

    def action_open_purchase_orders(self):
        res = super().action_open_purchase_orders()
        purchase_ids = list(set(
            self.product_line_ids.purchase_order_line_id.order_id.ids +
            self.product_line_ids.purchase_order_line_ids.order_id.ids
        ))
        res['domain'] = [('id', 'in', purchase_ids)]
        return res

    def action_confirm(self):
        super().action_confirm()
        for request in self:
            partner_ids = request.category_id.follower_ids.ids
            request.message_subscribe(partner_ids=partner_ids)

    def _track_subtype(self, init_values):
        self.ensure_one()
        if self.category_id.follower_ids:
            if 'request_status' in init_values and self.request_status == 'approved':
                return self.env.ref('cll_approval.cll_approval_request_approved')
            if 'request_status' in init_values and self.request_status == 'refused':
                return self.env.ref('cll_approval.cll_approval_request_refused')
        return super()._track_subtype(init_values)


class ApprovalProductLine(models.Model):
    _inherit = 'approval.product.line'

    product_uom_id = fields.Many2one(
        'uom.uom', string="Unit of Measure",
        compute="_compute_product_uom_id", store=True, readonly=False, precompute=True,
        domain='[("id", "in", allowed_uom_ids)]')

    allowed_uom_ids = fields.Many2many('uom.uom', compute='_compute_allowed_uom_ids')
    qty_to_purchase = fields.Float(string="Quantity To Purchase", compute="_compute_qty_to_purchase",
                                   inverse="_inverse_qty_to_purchase", store=True, digits='Product Unit of Measure', )
    qty_purchased = fields.Float(string="Purchased Qty",
                                 compute="_compute_qty_purchased", store=True, digits='Product Unit of Measure', )

    purchase_order_line_ids = fields.Many2many(
        comodel_name='purchase.order.line',
        relation='approval_product_line_purchase_rel', column1='approval_product_line_id', column2='purchase_line_id',
        string='Purchase Order Lines', readonly=True, copy=False)

    @api.depends('product_id')
    def _compute_product_uom_id(self):
        for line in self:
            if not line.product_uom_id or (line.product_id.uom_id.id != line.product_uom_id.id):
                line.product_uom_id = line.product_id.uom_id

    @api.depends('product_id', 'product_id.uom_id', 'product_id.uom_ids')
    def _compute_allowed_uom_ids(self):
        for line in self:
            line.allowed_uom_ids = line.product_id.uom_id | line.product_id.uom_ids

    @api.constrains('qty_to_purchase', 'quantity')
    def _check_qty_to_purchase(self):
        for line in self:
            decimal_precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
            if float_compare(line.quantity - line.qty_purchased, line.qty_to_purchase,
                             precision_digits=decimal_precision) < 0:
                raise ValidationError(
                    "The remaining quantity (quantity - qty_purchased) cannot be less than the quantity to purchase.")

    # def _get_purchase_order_values(self, vendor):
    #     vals =  super()._get_purchase_order_values(vendor)
    #     if self.approval_request_id.facility_id:is_rfq
    #         vals['facility_id'] = self.approval_request_id.facility_id.id
    #         vals['partner_id'] = self.company_id.vendor_id.id
    #     return vals

    @api.depends('quantity', 'qty_purchased', 'approval_request_id.request_status',
                 'purchase_order_line_ids.order_id.state', 'purchase_order_line_ids.product_qty')
    def _compute_qty_to_purchase(self):
        for line in self:
            if line.approval_request_id._origin.request_status == 'rfq':
                line.qty_to_purchase = line.quantity - line.qty_purchased
            else:
                line.qty_to_purchase = 0

    def _inverse_qty_to_purchase(self):
        pass

    @api.depends('quantity', 'purchase_order_line_ids.order_id.state', 'purchase_order_line_ids.product_qty')
    def _compute_qty_purchased(self):
        """
        Compute the quantity invoiced. If case of a refund, the quantity invoiced is decreased. Note
        that this is the case only if the refund is generated from the SO and that is intentional: if
        a refund made would automatically decrease the invoiced quantity, then there is a risk of reinvoicing
        it automatically, which may not be wanted at all. That's why the refund has to be created from the SO
        """
        for line in self:
            qty_purchased = 0.0
            for purchase_line in line.purchase_order_line_ids:
                if purchase_line.order_id.state != 'cancel':
                    qty_purchased += purchase_line.uom_id._compute_quantity(purchase_line.product_qty,
                                                                                    line.product_uom_id)
            # if line.purchase_order_line_id and line.purchase_order_line_id.order_id.state !='cancel':
            #     purchase_line = line.purchase_order_line_id
            #     qty_purchased += purchase_line.product_uom._compute_quantity(purchase_line.product_qty,
            #                                                                  line.product_uom_id)

            line.qty_purchased = qty_purchased


class ApprovalRequisitionLine(models.Model):
    _name = 'approval.requisition.line'
    _description = "Approval Requisition"
    _check_company_auto = True

    approval_request_id = fields.Many2one('approval.request', required=True)
    description = fields.Char(
        "Description", required=True,
        compute="_compute_description", store=True, readonly=False, precompute=True)
    company_id = fields.Many2one(
        string='Company', related='approval_request_id.company_id',
        store=True, readonly=True, index=True)
    product_id = fields.Many2one('product.product', string="Products", check_company=True)
    product_uom_id = fields.Many2one(
        'uom.uom', string="Unit of Measure",
        compute="_compute_product_uom_id", store=True, precompute=True,
        domain='[("id", "in", allowed_uom_ids)]')
    allowed_uom_ids = fields.Many2many('uom.uom', compute='_compute_allowed_uom_ids')
    quantity = fields.Float("Quantity", default=1.0)
    qty_on_hand = fields.Float("On Hand", compute='_compute_qty_at_date')
    qty_available = fields.Float("Available", compute='_compute_qty_at_date')
    qty_to_transfer = fields.Float("Qty To Transfer", compute='_compute_qty_to_transfer',
                                   inverse='_inverse_qty_to_transfer', store=True)
    qty_transferred = fields.Float("Transferred Qty", compute="_compute_qty_transferred", store=True,
                                   digits='Product Unit of Measure', )
    stock_move_ids = fields.One2many(
        'stock.move', 'approval_requisition_line_id',
        string='Requisition Lines', readonly=True, copy=False)

    def _inverse_qty_to_transfer(self):
        pass

    @api.depends('product_id')
    def _compute_description(self):
        for line in self:
            line.description = line.product_id.description_purchase or line.product_id.display_name

    @api.depends('product_id', 'product_id.uom_id', 'product_id.uom_ids')
    def _compute_allowed_uom_ids(self):
        for line in self:
            line.allowed_uom_ids = line.product_id.uom_id | line.product_id.uom_ids

    @api.depends('product_id')
    def _compute_product_uom_id(self):
        for line in self:
            if not line.product_uom_id or (line.product_id.uom_id.id != line.product_uom_id.id):
                line.product_uom_id = line.product_id.uom_id

    @api.constrains('qty_to_transfer', 'quantity')
    def _check_qty_to_transfer(self):
        for line in self:
            decimal_precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
            if float_compare(line.quantity, line.qty_transferred, precision_digits=decimal_precision) < 0:
                raise ValidationError(
                    "The remaining quantity cannot be less than the quantity to transfer.")

    @api.depends('quantity', 'qty_transferred', 'approval_request_id.request_status',
                 'stock_move_ids.state', 'stock_move_ids.quantity')
    def _compute_qty_to_transfer(self):
        for line in self:
            if line.approval_request_id._origin.request_status in ('approved', 'transfer'):
                line.qty_to_transfer = line.quantity - line.qty_transferred
            else:
                line.qty_to_transfer = 0

    @api.depends('quantity', 'stock_move_ids.picking_id.state', 'stock_move_ids.quantity',
                 'stock_move_ids.product_uom_qty')
    def _compute_qty_transferred(self):
        """
        Compute the quantity invoiced. If case of a refund, the quantity invoiced is decreased. Note
        that this is the case only if the refund is generated from the SO and that is intentional: if
        a refund made would automatically decrease the invoiced quantity, then there is a risk of reinvoicing
        it automatically, which may not be wanted at all. That's why the refund has to be created from the SO
        """
        for line in self:
            qty_transferred = 0.0

            for stock_move in line.stock_move_ids:
                if stock_move.state != 'cancel':
                    qty_transferred += stock_move.uom_id._compute_quantity(
                        stock_move.product_uom_qty, line.product_uom_id)
            line.qty_transferred = qty_transferred

    @api.depends(
        'product_id', 'quantity', 'product_uom_id', 'approval_request_id.date',
        'stock_move_ids', 'stock_move_ids.forecast_expected_date', 'stock_move_ids.forecast_availability',
        'approval_request_id.src_warehouse_id')
    def _compute_qty_at_date(self):
        qty_processed_per_product = defaultdict(lambda: 0)
        grouped_lines = defaultdict(lambda: self.env['approval.requisition.line'])

        # 🔹 Ensure all records are assigned something
        for line in self:
            line.qty_on_hand = 0.0
            line.qty_available = 0.0

        # Group lines by warehouse and date
        for line in self.filtered(lambda l: l.approval_request_id._origin.request_status not in ('cancel', 'refused')):
            grouped_lines[(line.approval_request_id.src_warehouse_id.id, line.approval_request_id.date)] |= line

        # Process each group
        for (warehouse, scheduled_date), lines in grouped_lines.items():
            warehouse_rec = self.env['stock.warehouse'].browse(warehouse)

            product_qties = lines.mapped('product_id').with_context(
                to_date=scheduled_date,
                location=warehouse_rec.view_location_id.id,
            ).read([
                'qty_available',
                'free_qty',
                'virtual_available',
            ])
            qties_per_product = {
                product['id']: (product['qty_available'], product['free_qty'], product['virtual_available'])
                for product in product_qties
            }

            for line in lines:
                qty_available_today, free_qty_today, _virtual_available_at_date = qties_per_product.get(
                    line.product_id.id, (0, 0, 0)
                )

                line.qty_on_hand = qty_available_today - qty_processed_per_product[line.product_id.id]
                line.qty_available = free_qty_today - qty_processed_per_product[line.product_id.id]

    def _create_stock_moves(self, picking):
        values = []
        for line in self:
            for val in line._prepare_stock_moves(picking):
                values.append(val)

        return self.env['stock.move'].create(values)

    def _prepare_stock_moves(self, picking):
        """ Prepare the stock moves data for one order line. This function returns a list of
        dictionary ready to be used in stock.move's create()
        """
        self.ensure_one()
        res = []
        if self.product_id.type not in ['product', 'consu']:
            return res

        res.append(self._prepare_stock_move_vals(picking, self.qty_to_transfer, self.product_uom_id))
        return res

    def _prepare_stock_move_vals(self, picking, product_uom_qty, product_uom):
        date_planned = fields.Datetime.now()
        return {
            # truncate to 2000 to avoid triggering index limit error
            # TODO: remove index in master?
            'inventory_name': (self.product_id.display_name or '')[:2000],
            'description_picking': self.description,
            'product_id': self.product_id.id,
            'date': date_planned,
            'date_deadline': date_planned,
            'location_id': picking.location_id.id,
            'location_dest_id': picking.location_dest_id.id,
            'picking_id': picking.id,
            # 'partner_id': picking.partner_id.id,
            'state': 'draft',
            'approval_requisition_line_id': self.id,
            'company_id': self.approval_request_id.company_id.id,
            'picking_type_id': picking.picking_type_id.id,
            # 'origin': self.approval_request_id.name,
            # 'warehouse_id': picking.picking_type_id.warehouse_id.id,
            'product_uom_qty': product_uom_qty,
            'uom_id': product_uom.id

        }
