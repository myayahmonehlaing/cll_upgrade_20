# -*- coding: utf-8 -*-
from odoo import api, fields, models, Command, _, SUPERUSER_ID
from odoo.exceptions import UserError

@staticmethod
def get_domain(**kwargs):
    """Helper function to generate domain filters dynamically."""
    return [(key, '=', value) for key, value in kwargs.items()]

class purchase_order(models.Model):

    _inherit = "purchase.order"

    auto_generated = fields.Boolean(string='Auto Generated Purchase Order', copy=False)
    auto_sale_order_id = fields.Many2one('sale.order', string='Source Sales Order', readonly=True, copy=False)

    def is_vendor_a_company(self, vendor_id):
        return self.env['res.company'].with_user(SUPERUSER_ID).search([('partner_id', '=', vendor_id.id)], limit=1)

    def get_company_center(self, domain):
        """Fetch the company center based on the provided domain."""
        centers = self.env['inter.center.facility'].with_user(SUPERUSER_ID).search(domain, order='create_date DESC')
        if len(centers) > 1:
            if self.facility_id:
                centers = centers.filtered(lambda center: center.facility_id == self.facility_id)
                if not centers:
                    raise UserError(_(
                        'No inter-company center is configured for facility "%s".',
                        self.facility_id.display_name,
                    ))
            if len(centers) > 1:
                centers = centers.filtered(lambda center: center.partner_id == self.partner_id)
                if not centers:
                    raise UserError(_(
                        'No inter-company center is configured for Vendor "%s".',
                        self.partner_id.display_name,
                    ))
        return centers.center_id

    def _match_by_name(self, product, center_lines):
        """Match a line by product name within center lines."""
        return center_lines.filtered(lambda l: l.product_name == product.name)

    def get_center_line(self, center, product):
        """Retrieve the most recent sale center product line based on center and product."""
        domain = get_domain(center_id=center.id, product_code=product.default_code)
        center_line_ids= self.env['sale.center.product.line'].with_user(SUPERUSER_ID).search(domain, order='create_date DESC')
        if center_line_ids:
            if len(center_line_ids) == 1:
                return center_line_ids
            matched= self._match_by_name(product, center_line_ids)
            if matched and len(matched) == 1:
                return matched
        return False

    def button_approve(self, force=False):
        """ Generate inter company sales order for sub-con"""
        res = super(purchase_order, self).button_approve(force=force)

        for order in self:
            # get the company from partner then trigger action of intercompany relation
            company_rec = self.env['res.company']._find_company_from_partner(order.partner_id.id)
            if company_rec and company_rec.sub_rule_type == 'sub_purchase' and (not order.auto_generated) and self.is_vendor_a_company(order.partner_id):
                order.with_user(company_rec.sub_intercompany_user_id).with_context(default_company_id=company_rec.id).with_company(company_rec).inter_company_create_sale_order_sub(company_rec)
        return res

    def inter_company_create_sale_order_sub(self, company):
        """ Create a Sales Order from the current PO (self)
            Note : In this method, reading the current PO is done as sudo, and the creation of the derived
            SO as intercompany_user, minimizing the access right required for the trigger user.
            :param company : the company of the created PO
            :rtype company : res.company record
        """

        # find user for creating and validation SO/PO from partner company
        sub_intercompany_uid = company.sub_intercompany_user_id and company.sub_intercompany_user_id.id or False
        if not sub_intercompany_uid:
            raise UserError(_(
                'Provide at least one user for inter company relation for %(name)s',
                name=company.name,
            ))
        # check intercompany user access rights
        if not self.env['sale.order'].check_access_rights('create', raise_exception=False):
            raise UserError(_(
                "Inter company user of company %(name)s doesn't have enough access rights",
                name=company.name,
            ))

        for rec in self:
            # check pricelist currency should be same with SO/PO document
            company_partner = rec.company_id.partner_id.with_user(sub_intercompany_uid)
            if company_partner.property_product_pricelist and \
               rec.currency_id.id != company_partner.property_product_pricelist.currency_id.id:
                raise UserError(_(
                    'You cannot create SO from PO because sale price list currency is different '
                    'than purchase price list currency.\n'
                    'The currency of the SO is obtained from the pricelist of the company partner.\n\n'
                    '(SO currency: %(so_currency)s, Pricelist: %(pricelist)s, Partner: %(partner)s (ID: %(id)s))',
                    so_currency=rec.currency_id.name,
                    pricelist=company_partner.property_product_pricelist.display_name,
                    partner=company_partner.display_name,
                    id=company_partner.id,
                ))

            # create the SO and generate its lines from the PO lines
            # read it as sudo, because inter-compagny user can not have the access right on PO
            direct_delivery_address = rec.picking_type_id.warehouse_id.partner_id.id or rec.dest_address_id.id
            sale_order_data = rec.sudo()._prepare_sale_order_data_sub(
                rec.name, company_partner, company,
                direct_delivery_address or False)
            inter_user = self.env['res.users'].sudo().browse(sub_intercompany_uid)
            # lines are browse as sudo to access all data required to be copied on SO line (mainly for company dependent field like taxes)
            for line in rec.order_line.with_company(rec.company_id):
                if line.product_id.service_to_purchase:
                    order_line_data = rec._prepare_sale_order_line_data_sub(line, company)
                    if order_line_data:
                        sale_order_data['order_line'] += [(0, 0, order_line_data)]

            if sale_order_data.get('order_line'):
                sale_order = self.env['sale.order'].with_context(allowed_company_ids=inter_user.company_ids.ids).with_user(sub_intercompany_uid).create(sale_order_data)
                msg = _("Automatically generated from %(origin)s of company %(company)s.", origin=self.name, company=rec.company_id.name)
                purchase_msg = _("Automatically generated Sale Order %(origin)s for company %(company)s.", origin=sale_order.name, company=sale_order.company_id.name)
                sale_order.message_post(body=msg)
                rec.message_post(body=purchase_msg)

                # write vendor reference field on PO
                if not rec.partner_ref:
                    rec.partner_ref = sale_order.name

                #Validation of sales order
                if company.auto_validation_sub:
                    sale_order.with_user(sub_intercompany_uid).action_confirm()

    def _prepare_sale_order_data_sub(self, name, partner, company, direct_delivery_address):
        """ Generate the Sales Order values from the PO
            :param name : the origin client reference
            :rtype name : string
            :param partner : the partner reprenseting the company
            :rtype partner : res.partner record
            :param company : the company of the created SO
            :rtypepartner_addr company : res.company record
            :param direct_delivery_address : the address of the SO
            :rtype direct_delivery_address : res.partner record
        """
        self.ensure_one()
        partner_addr = partner.sudo().address_get(['invoice', 'delivery', 'contact'])
        warehouse = company.sub_warehouse_id and company.sub_warehouse_id.company_id.id == company.id and company.sub_warehouse_id or False
        center_id = self.get_company_center(get_domain(company_id=self.company_id.id))

        if center_id:
            warehouse = center_id.warehouse_id
        if not warehouse:
            raise UserError(_('Configure correct warehouse for company(%s) from Menu: Settings/Users/Companies', company.name))
        return {
            'name': self.env['ir.sequence'].sudo().next_by_code('sale.order') or '/',
            'company_id': company.id,
            'team_id': self.env['crm.team'].with_context(allowed_company_ids=company.ids)._get_default_team_id(domain=[('company_id', '=', company.id)]).id,
            'warehouse_id': warehouse.id,
            'facility_id': warehouse.facility_id.id if warehouse.facility_id else False,
            'client_order_ref': name,
            'partner_id': partner.id,
            'pricelist_id': partner.property_product_pricelist.id,
            'partner_invoice_id': partner_addr['invoice'],
            'date_order': self.date_order,
            'fiscal_position_id': partner.property_account_position_id.id,
            'payment_term_id': partner.property_payment_term_id.id,
            'user_id': False,
            'auto_generated': True,
            'auto_purchase_order_id': self.id,
            'partner_shipping_id': direct_delivery_address or partner_addr['delivery'],
            'order_line': [],
            'client_order_ref': self.partner_ref,
            'refer_specific' : self.refer_specific,
            'origin' : self.facility_id.display_name if self.facility_id else None
        }

    @api.model
    def _prepare_sale_order_line_data_sub(self, line, company):
        """ Generate the Sales Order Line values from the PO line
            :param line : the origin Purchase Order Line
            :rtype line : purchase.order.line record
            :param company : the company of the created SO
            :rtype company : res.company record
        """

        # adds a product_custom_attribute_value_ids if the PO was generated from an SO
        so_lines = self.env['stock.move'].browse(line.move_ids._rollup_move_dests(set())).mapped('sale_line_id')
        so_line = so_lines[0] if so_lines else line.move_dest_ids.sale_line_id
        pcavs = so_line.product_custom_attribute_value_ids
        pcavs_vals_list = []
        for pcav in pcavs:
            pcavs_vals_list.append(Command.create({
                'custom_product_template_attribute_value_id': pcav.custom_product_template_attribute_value_id.id,
                'custom_value': pcav.custom_value,
            }))

        center_id = self.get_company_center(get_domain(company_id=self.company_id.id))

        if center_id:
            center_line = self.get_center_line(center=center_id, product=line.product_id)
            if not center_line:
                raise UserError(_("Product [%s] is not found in Center [%s] lines.",line.product_id.name, center_id.name))
            if center_line and center_line.product_id:
                name = center_line.product_id.name
                product_id = center_line.product_id.id
                quantity = line.product_qty
                product_uom_id = center_line.product_id.uom_id.id
                customer_lead = center_line.product_id.sale_delay or 0.0
                return {
                    'name': name,
                    'product_uom_qty': quantity,
                    'product_id': product_id,
                    'product_uom_id': product_uom_id,
                    'product_custom_attribute_value_ids': pcavs_vals_list,
                    'price_unit': line.price_unit or 0.0,
                    'customer_lead': customer_lead,
                    'company_id': company.id,
                    'display_type': line.display_type,
                    'analytic_distribution' : {f"{center_id.analytic_account_id.id}": 100.0}
                }
