# models/charm_analytic_helper.py
# pylint: disable= too-many-arguments, too-many-positional-arguments, broad-exception-caught
import logging

from odoo import models

_logger = logging.getLogger(__name__)

DEFAULT_ANALYTIC = "OPD"

class CharmAnalyticHelper(models.Model):
    _name = "charm.analytic.helper"
    _description = "Charm Analytic Helper"

    def get_analytic_value(
        self, val, warehouse_id, facility_id, product_tmpl_id, company_id
    ):
        """
        Main method to retrieve the analytic value based on input parameters.
        Reuses the CSV import analytic logic.
        """
        try:
            plan_id = self._get_plan_id_by_warehouse(warehouse_id) or (
                self._get_plan_id_by_facility(facility_id) if facility_id else False
            )

            if not val:
                product_category_id = self._get_product_category_id(product_tmpl_id)
                if product_category_id:
                    analytic_model_id = self._get_analytic_model(
                        category_id=product_category_id.id, company_id=company_id
                    )
                    if analytic_model_id:
                        if len(analytic_model_id.mapped("analytic_distribution")) == 1:
                            return analytic_model_id.analytic_distribution
                        return self._get_matching_analytic_accounts(
                            analytic_model_id=analytic_model_id, plan_id=plan_id
                        )
                val = DEFAULT_ANALYTIC  # Default value if no category or analytic model is found
            # Construct the domain for search
            domain = [("name", "=ilike", val)]

            company = self.env["res.company"].sudo().browse(company_id)
            # Add plan ID filter if the company uses facility code to determine prefix
            if plan_id and company.use_facility_code_to_determine_prefix:
                domain.append(("plan_id", "=", plan_id.id))

            domain += [("company_id", "=", company_id)]

            # Search for the analytic account
            account_id = (
                self.env["account.analytic.account"].sudo().search(domain, limit=1)
            )

            if account_id:
                return {f"{account_id.id}": 100.0}

            return None

        except Exception as e:
            _logger.warning("Error in get_analytic_value: {%s}", str(e))
            return None

    def _get_plan_id_by_warehouse(self, warehouse_id):
        """
        Retrieve the plan ID by the warehouse ID.
        """
        if not warehouse_id:
            return False

        warehouse = self.env["stock.warehouse"].sudo().browse(warehouse_id)
        if warehouse and warehouse.name:
            return (
                self.env["account.analytic.plan"]
                .sudo()
                .search([("name", "=ilike", warehouse.name)], limit=1)
            )
        return False

    def _get_plan_id_by_facility(self, facility_id):
        """
        Retrieve the plan ID by the facility ID.
        """
        if not facility_id:
            return False

        return (
            self.env["account.analytic.plan"]
            .sudo()
            .search([("facility_id", "=", facility_id)], limit=1)
        )

    def _get_product_category_id(self, product_tmpl_id):
        """
        Retrieve the product category ID for a given product template.
        """
        if not product_tmpl_id:
            return None

        product = self.env["product.template"].sudo().browse(product_tmpl_id)
        return product.categ_id if product else None

    def _get_matching_analytic_accounts(self, analytic_model_id, plan_id):
        """
        Get matching analytic accounts from the distribution model.
        """
        if not analytic_model_id or not plan_id:
            return None

        result = {}
        for analytic_dict in analytic_model_id.mapped("analytic_distribution"):
            for account_id, value in analytic_dict.items():
                account = (
                    self.env["account.analytic.account"].sudo().browse(int(account_id))
                )
                if account and account.plan_id == plan_id:
                    result[str(account_id)] = value

        return result if result else None

    def _get_analytic_model(self, category_id, company_id):
        """
        Get analytic distribution model by product category.
        """
        if not category_id:
            return False

        return (
            self.env["account.analytic.distribution.model"]
            .sudo()
            .search(
                [
                    ("product_categ_id", "=", category_id),
                    ("company_id", "=", company_id),
                ],
                limit=1,
            )
        )
