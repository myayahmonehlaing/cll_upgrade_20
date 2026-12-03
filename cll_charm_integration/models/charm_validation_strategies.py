# models/charm_validation_strategies.py
import logging

from odoo import _
from odoo.exceptions import ValidationError

from ..dataclasses.charm_enums import ValidationRule

_logger = logging.getLogger(__name__)


class BaseValidationStrategy:
    """Base strategy for VALIDATION ONLY - no creation"""

    def __init__(self, env, config, context_data=None):
        self.env = env
        self.config = config
        self.model = config.get("model")
        self.field = config.get("field")
        self.rule = config.get("validation_rule")
        self.context_data = context_data or {}

    def validate(self, value):
        """VALIDATE ONLY - checks if record exists"""
        if not value:
            if self.rule == ValidationRule.REQUIRED:
                raise ValidationError(
                    _("'%s' is required but no value provided")
                    % self.config.get("column")
                )
            return False

        record = self._search(value)

        if record:
            return record

        if not record:
            raise ValidationError(
                _("%s '%s' not found in Odoo") % (self.config.get("column"), value)
            )
        return False

    def _search(self, value):
        """Search for record"""
        domain = [(self.field, "=ilike", value)]

        # if self.context_data.get('company_id'):
        #     domain.append(('company_id', '=', self.context_data.get('company_id')))

        return self.env[self.model].sudo().search(domain, limit=1)


class PartnerValidationStrategy(BaseValidationStrategy):
    """Validation strategy for partner - NO creation"""

    def _search(self, value):
        domain = [(self.field, "=ilike", value)]

        # if self.context_data.get("company_id"):
        #     domain.append(("company_id", "=", self.context_data.get("company_id")))

        partner = self.env[self.model].sudo().search(domain, limit=1)

        if not partner and self.config.get("_key") == "PATIENT":
            charm_patient_id = self.context_data.get("patient_details", {}).get(
                "patient_id"
            )
            if charm_patient_id:
                partner = (
                    self.env[self.model]
                    .sudo()
                    .search(
                        [
                            ("charm_patient_id", "=", charm_patient_id),
                            # ("company_id", "=", self.context_data.get("company_id")),
                        ],
                        limit=1,
                    )
                )

        return partner


class ReferValidationStrategy(BaseValidationStrategy):
    """Validation strategy for partner - NO creation"""

    def _search(self, value):
        domain = [(self.field, "=ilike", value)]

        # if self.context_data.get("company_id"):
        #     domain.append(("company_id", "=", self.context_data.get("company_id")))

        return self.env["res.partner"].sudo().search(domain, limit=1)


class ProviderValidationStrategy(BaseValidationStrategy):
    """Validation strategy for partner - NO creation"""

    def _search(self, value):
        domain = [(self.field, "=ilike", value)]

        # if self.context_data.get("company_id"):
        #     domain.append(("company_id", "=", self.context_data.get("company_id")))

        return self.env["res.partner"].sudo().search(domain, limit=1)


class FacilityValidationStrategy(BaseValidationStrategy):
    """Validation strategy for facility - NO creation"""

    def _search(self, value):
        facility = super()._search(value)

        if facility and not facility.is_sync:
            raise ValidationError(
                _(
                    "Facility '%s' exists but sync is not enabled. "
                    "Please enable 'is_sync' for this facility in Odoo."
                )
                % value
            )

        return facility


class ProductValidationStrategy(BaseValidationStrategy):
    """Validation strategy for product - NO creation, with sale center fallback"""

    @classmethod
    def _purchase_service_match_supplier(cls, center_line_id):
            # determine vendor of the order (take the first matching company and product)
            suppliers = center_line_id.product_id._select_seller(partner_id=center_line_id.partner_id)
            if not suppliers:
                raise ValidationError(_("There is no vendor associated to the product %s. Please define a vendor for this product.", center_line_id.product_id.display_name))
            return True

    def _search(self, value):
        product_id = False
        company_id = self.env['res.company'].browse(self.context_data.get("company_id")) if self.context_data.get("company_id") else None
        if company_id and company_id.right_sale:
            center_lines = self._get_sale_center_lines(value)
            if center_lines:
                product_id = center_lines.product_id
                if product_id.service_to_purchase:
                    self._purchase_service_match_supplier(center_line_id=center_lines)

        elif not product_id:
            products = self.env[self.model].sudo().search([(self.field, "=ilike", value)])
            if products:
                if len(products) == 1:
                    product_id = products
                elif len(products) > 1:
                    # Match by product name from invoice data
                    product_name = self.context_data.get('product_name', '')
                    if product_name:
                        matched = products.filtered(
                            lambda p: p.name and product_name.lower() == p.name.lower()
                        )
                        if matched and len(matched) == 1:
                            product_id = matched
        if not product_id:
            raise ValidationError(
                _("%s '%s' ['%s'] not found in Odoo") % (self.config.get("column"), value, self.context_data.get("product_name"))
            )
        return product_id

    def _get_sale_center_lines(self, value):
        center_lines = (
            self.env["sale.center.product.line"]
            .sudo()
            .search(
                [
                    ("product_code", "=ilike", value),
                    (
                        "center_id.warehouse_id",
                        "=",
                        self.context_data.get("warehouse_id"),
                    ),
                ]
            )
        )
        if len(center_lines) > 1 and self.context_data.get("product_name"):
            matched = center_lines.filtered(
                lambda line: line.product_name.lower() == self.context_data.get("product_name").lower()
            )
            if matched:
                center_lines = matched

        return center_lines


class LotValidationStrategy(BaseValidationStrategy):
    """Validation strategy for LOT - REQUIRED, NO creation, skips if product has no tracking"""

    def validate(self, value):
        """VALIDATE ONLY - checks if lot exists, skips if product has no tracking"""
        if not value:
            if self.rule == ValidationRule.REQUIRED:
                # Check if product has tracking before raising error
                product = self.context_data.get("product")
                if product and product.product_tmpl_id.tracking == "none":
                    # No tracking - skip validation
                    _logger.info(
                        "Product %s has no tracking, skipping lot validation",
                        product.display_name,
                    )
                    return True
                raise ValidationError(
                    _("'%s' is required but no value provided")
                    % self.config.get("column")
                )
            return False

        # Get product from context
        product = self.context_data.get("product")

        # If product has no tracking, skip validation
        if product and product.product_tmpl_id.tracking == "none":
            _logger.info(
                "Product %s has no tracking, skipping lot validation for value '%s'",
                product.display_name,
                value,
            )
            return True

        # Search for lot
        record = self._search(value)

        if record:
            return record

        if self.rule == ValidationRule.REQUIRED:
            raise ValidationError(
                _("%s '%s' not found in Odoo") % (self.config.get("column"), value)
            )
        return False

    def _search(self, value):
        """Search for lot with product context"""
        domain = [(self.field, "=ilike", value)]
        if self.context_data.get("company_id"):
            domain.append(("company_id", "=", self.context_data.get("company_id")))

        # If product_id is available in context, add to domain
        if self.context_data.get("product_id"):
            domain.append(("product_id", "=", self.context_data.get("product_id")))

        return self.env[self.model].sudo().search(domain, limit=1)


class ValidationStrategyFactory:
    """Factory for validation strategies - NO creation"""

    _strategies = {
        "stock.warehouse": BaseValidationStrategy,
        "res.partner": PartnerValidationStrategy,
        "res.partner.provider": ProviderValidationStrategy,
        "res.partner.refer": ReferValidationStrategy,
        "res.facility": FacilityValidationStrategy,
        "res.partner.group": BaseValidationStrategy,
        "sale.order": BaseValidationStrategy,
        "product.product": ProductValidationStrategy,
        "account.analytic.account": BaseValidationStrategy,
        "stock.lot": LotValidationStrategy,
    }

    @classmethod
    def get_strategy(cls, env, model, config, context_data=None):
        """Get the appropriate validation strategy for the given model"""
        strategy_class = cls._strategies.get(model, BaseValidationStrategy)
        return strategy_class(env=env, config=config, context_data=context_data)


class CharmValidator:
    """Validator using strategy pattern - VALIDATION ONLY"""

    def __init__(self, env, context_data=None):
        self.env = env
        self.context_data = context_data or {}
        self.results = {}
        self.errors = []

    def validate(self, search_config, value, key=None):
        """VALIDATE ONLY - checks if record exists"""
        if not value:
            if search_config.get("validation_rule") == ValidationRule.REQUIRED:
                self.errors.append(
                    {
                        "field": key or search_config.get("column"),
                        "value": value,
                        "error": f"{search_config.get('column')} is required but no value provided",
                    }
                )
                raise ValidationError(
                    _("%s is required but no value provided")
                    % search_config.get("column")
                )
            # return False

        try:
            if key:
                search_config = search_config.copy()
                search_config["_key"] = key
            strategy = ValidationStrategyFactory.get_strategy(
                self.env, search_config.get("model"), search_config, self.context_data
            )

            result = strategy.validate(value)

            if result and not isinstance(result, bool):
                self.results[key or search_config.get("column")] = result
                self._update_context(key, result)

            return result

        except ValidationError as e:
            self.errors.append(
                {
                    "field": key or search_config.get("column"),
                    "value": value,
                    "error": str(e),
                }
            )
            raise

    def _update_context(self, key, record):
        mapping = {
            "WAREHOUSE": ("warehouse_id", record.id),
            "FACILITY_CODE": ("facility_id", record.id),
            "PATIENT": ("patient_id", record.id),
            "PROVIDER": ("provider_id", record.id),
            "PATIENT_CATEGORY": ("patient_category_id", record.id),
            "ORDER_REF": ("order_id", record.id),
            "LOT": ("lot_id", record.id),
        }

        if key in mapping:
            field, value = mapping[key]
            self.context_data[field] = value
            if key == "FACILITY_CODE" and hasattr(record, "company_id"):
                self.context_data["company_id"] = record.company_id.id
            if key == "WAREHOUSE":
                self.context_data["warehouse_id"] = record.id
