
# -*- coding: utf-8 -*-
# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models
from odoo.tools import SQL


class PosOrderReport(models.Model):
    _inherit = "report.pos.order"

    second_uom_id = fields.Many2one(
        "uom.uom",
        string="Second UOM",
    )

    def _select(self):
        return SQL("""
            WITH payment_method_by_order_line AS (
                SELECT
                    pol.id AS pos_order_line_id,
                    pm.pos_order_id AS pos_order_id,
                    (array_agg(pm.payment_method_id ORDER BY pm.id ASC))[1]
                        AS payment_method_id
                FROM pos_order_line pol
                LEFT JOIN pos_order po
                    ON po.id = pol.order_id
                LEFT JOIN pos_payment pm
                    ON pm.pos_order_id = po.id
                GROUP BY pol.id, pm.pos_order_id
            ),
            first_pos_category AS (
                SELECT
                    pt.id AS product_template_id,
                    (array_agg(pc.id))[1] AS id
                FROM product_template pt
                LEFT JOIN pos_category_product_template_rel pcpt
                    ON pt.id = pcpt.product_template_id
                LEFT JOIN pos_category pc
                    ON pcpt.pos_category_id = pc.id
                GROUP BY pt.id
            )
            SELECT
                l.id AS id,
                1 AS nbr_lines,
                s.date_order AS date,

                ROUND(
                    l.price_subtotal
                    / COALESCE(NULLIF(s.currency_rate, 0), 1.0),
                    cu.decimal_places
                ) AS price_subtotal_excl,

                COALESCE(l.custom_qty, l.qty) AS product_qty,

                l.second_uom_id AS second_uom_id,

                l.qty * l.price_unit
                    / COALESCE(NULLIF(s.currency_rate, 0), 1.0)
                    AS price_sub_total,

                ROUND(
                    l.price_subtotal_incl
                    / COALESCE(NULLIF(s.currency_rate, 0), 1.0),
                    cu.decimal_places
                ) AS price_total,

                (l.qty * l.price_unit) * (l.discount / 100.0)
                    / COALESCE(NULLIF(s.currency_rate, 0), 1.0)
                    AS total_discount,

                CASE
                    WHEN l.qty * u.factor = 0 THEN NULL
                    ELSE
                        (
                            l.qty * l.price_unit
                            / COALESCE(NULLIF(s.currency_rate, 0), 1.0)
                        )
                        / (l.qty * u.factor)::decimal
                END AS average_price,

                CAST(
                    to_char(
                        date_trunc('day', s.date_order)
                        - date_trunc('day', s.create_date),
                        'DD'
                    ) AS INT
                ) AS delay_validation,

                s.id AS order_id,
                s.partner_id AS partner_id,
                s.state AS state,
                s.user_id AS user_id,
                s.company_id AS company_id,
                s.sale_journal AS journal_id,

                l.product_id AS product_id,
                pt.categ_id AS product_categ_id,
                p.product_tmpl_id,

                ps.config_id,
                s.pricelist_id,
                s.session_id,

                s.account_move IS NOT NULL AS invoiced,

                (
                    l.price_subtotal
                    - COALESCE(l.total_cost, 0)
                        / COALESCE(NULLIF(s.currency_rate, 0), 1.0)
                ) * CASE
                    WHEN s.is_refund THEN -1
                    ELSE 1
                END AS margin,

                pm.payment_method_id AS payment_method_id,
                fpc.id AS pos_categ_id

        """)

    def _from(self):
        return SQL("""
            FROM pos_order_line AS l
            INNER JOIN pos_order s
                ON s.id = l.order_id
            LEFT JOIN product_product p
                ON l.product_id = p.id
            LEFT JOIN product_template pt
                ON p.product_tmpl_id = pt.id
            LEFT JOIN uom_uom u
                ON u.id = pt.uom_id
            LEFT JOIN uom_uom suom
                ON l.second_uom_id = suom.id
            LEFT JOIN pos_session ps
                ON s.session_id = ps.id
            LEFT JOIN res_company co
                ON s.company_id = co.id
            LEFT JOIN res_currency cu
                ON co.currency_id = cu.id
            LEFT JOIN payment_method_by_order_line pm
                ON pm.pos_order_line_id = l.id
            LEFT JOIN pos_payment_method ppm
                ON pm.payment_method_id = ppm.id
            LEFT JOIN first_pos_category fpc
                ON pt.id = fpc.product_template_id
        """)

    def _group_by(self):
        return SQL(
            "%s, l.second_uom_id, suom.factor",
            super()._group_by(),
        )


class SaleReport(models.Model):
    _inherit = "sale.report"

    def _select_pos(self):
        currency_rate = self._case_value_or_one("pos.currency_rate")
        account_rate = self._case_value_or_one(
            "account_currency_table.rate"
        )

        select_ = SQL("""
            -MIN(l.id) AS id,
            l.product_id AS product_id,
            NULL AS line_invoice_status,
            t.uom_id AS product_uom_id,

            SUM(
                CASE
                    WHEN l.custom_qty != l.qty THEN l.custom_qty
                    ELSE l.qty
                END
            ) AS product_uom_qty,

            SUM(l.qty_delivered) AS qty_delivered,
            SUM(l.qty - l.qty_delivered) AS qty_to_deliver,

            CASE
                WHEN pos.account_move IS NOT NULL THEN SUM(l.qty)
                ELSE 0
            END AS qty_invoiced,

            CASE
                WHEN pos.account_move IS NULL THEN SUM(l.qty)
                ELSE 0
            END AS qty_to_invoice,

            AVG(l.price_unit)
                / MIN(%s)
                * %s AS price_unit,

            SUM(l.price_subtotal_incl)
                / MIN(%s)
                * %s AS price_total,

            SUM(l.price_subtotal)
                / MIN(%s)
                * %s AS price_subtotal,

            CASE
                WHEN pos.account_move IS NULL
                    THEN SUM(l.price_subtotal)
                ELSE 0
            END
                / MIN(%s)
                * %s AS amount_to_invoice,

            CASE
                WHEN pos.account_move IS NOT NULL
                    THEN SUM(l.price_subtotal)
                ELSE 0
            END
                / MIN(%s)
                * %s AS amount_invoiced,

            COUNT(*) AS nbr,
            pos.name AS name,
            pos.date_order AS date,

            CASE
                WHEN pos.state = 'done' THEN 'sale'
                ELSE pos.state
            END AS state,

            NULL AS invoice_status,
            pos.partner_id AS partner_id,
            pos.user_id AS user_id,
            pos.company_id AS company_id,

            NULL AS campaign_id,
            NULL AS medium_id,
            NULL AS source_id,

            t.categ_id AS categ_id,
            pos.pricelist_id AS pricelist_id,
            pos.crm_team_id AS team_id,

            p.product_tmpl_id,
            partner.commercial_partner_id AS commercial_partner_id,
            partner.country_id AS country_id,
            partner.industry_id AS industry_id,
            partner.state_id AS state_id,
            partner.zip AS partner_zip,

            (SUM(p.weight) * l.qty / u.factor) AS weight,
            (SUM(p.volume) * l.qty / u.factor) AS volume,

            l.discount AS discount,

            SUM(
                l.price_unit * l.discount * l.qty / 100.0
                / %s
                * %s
            ) AS discount_amount,

            %s AS currency_id,
            concat('pos.order', ',', pos.id) AS order_reference
        """,
            currency_rate, account_rate,
            currency_rate, account_rate,
            currency_rate, account_rate,
            currency_rate, account_rate,
            currency_rate, account_rate,
            currency_rate, account_rate,
            self.env.company.currency_id.id,
        )

        additional_fields = self._select_additional_fields()
        additional_fields_info = self._fill_pos_fields(
            additional_fields
        )

        for fname, value in additional_fields_info.items():
            select_ += SQL(
                ", %s AS %s",
                SQL(value),
                SQL.identifier(fname),
            )

        return select_

    def _group_by_pos(self):
        return SQL("""
            l.order_id,
            l.product_id,
            l.price_unit,
            l.discount,
            l.custom_qty,
            l.qty,
            t.uom_id,
            t.categ_id,
            pos.id,
            pos.name,
            pos.date_order,
            pos.partner_id,
            pos.user_id,
            pos.state,
            pos.company_id,
            pos.pricelist_id,
            p.product_tmpl_id,
            partner.commercial_partner_id,
            partner.country_id,
            partner.industry_id,
            partner.state_id,
            partner.zip,
            u.factor,
            pos.crm_team_id,
            account_currency_table.rate,
            picking.warehouse_id
        """)
