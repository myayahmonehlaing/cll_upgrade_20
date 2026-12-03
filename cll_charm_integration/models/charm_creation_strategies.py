# models/charm_creation_strategies.py
# pylint: disable=raise-missing-from
import logging

from odoo import SUPERUSER_ID, _
from odoo.addons.cll_sale_import.dataclasses.datamodels import InvoiceStatus
from odoo.exceptions import ValidationError

from ..dataclasses.charm_enums import CreationRule

_logger = logging.getLogger(__name__)


class BaseCreationStrategy:
    """Base strategy for CREATION - creates if not found"""

    def __init__(self, env, config, context_data=None):
        self.env = env
        self.config = config
        self.model = config.get("model")
        self.field = config.get("field")
        self.create_method = config.get("create_method")
        self.context_data = context_data or {}

    def get_or_create(self, value):
        """
        Get existing record or create new one
        Returns: record or False
        """
        if not value:
            return False

        # First try to find existing record
        record = self._search(value)

        if record:
            return record

        # Not found - create it
        return self._create(value)

    def _search(self, value):
        """Search for existing record"""
        domain = [(self.field, "=ilike", value)]

        if self.context_data.get("company_id"):
            domain.append(("company_id", "=", self.context_data.get("company_id")))

        return self.env[self.model].sudo().search(domain, limit=1)

    def _create(self, value):
        """Create record - override in subclasses"""
        raise NotImplementedError(
            _("Create method not implemented for %s") % self.model
        )


class PatientCreationStrategy(BaseCreationStrategy):
    """Strategy for patient creation"""

    def _search(self, value):
        """Search for patient by ref or charm_patient_id"""
        domain = [(self.field, "=ilike", value)]

        if self.context_data.get("company_id"):
            domain.append(("company_id", "=", self.context_data.get("company_id")))

        partner = self.env[self.model].sudo().search(domain, limit=1)

        if not partner:
            charm_record_id = self.context_data.get("patient_details", {}).get(
                "patient_id"
            )
            if charm_record_id:
                partner = (
                    self.env[self.model]
                    .sudo()
                    .search(
                        [
                            ("charm_patient_id", "=", charm_record_id),
                            ("company_id", "=", self.context_data.get("company_id")),
                        ],
                        limit=1,
                    )
                )

        return partner

    def _create(self, value):
        """Create patient"""
        patient_details = self.context_data.get("patient_details", {})
        # company_id = self.context_data.get("company_id")
        patient_category_id = self.context_data.get("patient_category_id")
        address = patient_details.get("address_details", {})
        partner_vals = {
            "name": patient_details.get("patient_full_name", value),
            "ref": value,
            "charm_patient_id": patient_details.get("patient_id"),
            # "company_id": company_id,
            "street": address.get("address_line_1", ""),
            "street2": address.get("address_line_2", ""),
            "city": address.get("city", ""),
            "zip": address.get("zip_code", ""),
            "is_customer": True,
            "partner_group_id": patient_category_id,
        }

        if address.get("state"):
            state_id = (
                self.env["res.country.state"]
                .sudo()
                .search(
                    [
                        ("name", "ilike", address.get("state")),
                        ("country_id.code", "=", address.get("country", "US").upper()),
                    ],
                    limit=1,
                )
            )
            if state_id:
                partner_vals["state_id"] = state_id.id

        if address.get("country"):
            country = (
                self.env["res.country"]
                .sudo()
                .search([("code", "=", address.get("country").upper())], limit=1)
            )
            if country:
                partner_vals["country_id"] = country.id

        try:
            partner = self.env["res.partner"].with_user(SUPERUSER_ID).create(partner_vals)
            _logger.info("Created patient: %s (ID: %s)", value, partner.id)
            self.context_data["patient_id"] = partner.id
            return partner
        except Exception as e:
            _logger.error("Failed to create patient %s: %s", value, str(e))
            raise ValidationError(_("Failed to create patient: %s") % str(e))


class ProviderCreationStrategy(BaseCreationStrategy):
    """Strategy for provider creation"""

    def _search(self, value):
        """Search for existing record"""
        domain = [(self.field, "=ilike", value)]

        return self.env["res.partner"].sudo().search(domain, limit=1)

    def _create(self, value):
        """Create provider"""
        # company_id = self.context_data.get("company_id")

        try:
            provider = (
                self.env["res.partner"]
                .with_user(SUPERUSER_ID)
                .create(
                    {
                        "name": value,
                        # "company_id": company_id,
                        "is_provider": True,
                    }
                )
            )
            _logger.info("Created provider: %s (ID: %s)", value, provider.id)
            return provider
        except Exception as e:
            _logger.error("Failed to create provider %s: %s", value, str(e))
            raise ValidationError(_("Failed to create provider: %s") % str(e))


class ReferCreationStrategy(BaseCreationStrategy):
    """Strategy for refer creation"""

    def _search(self, value):
        """Search for existing record"""
        domain = [(self.field, "=ilike", value)]

        return self.env["res.partner"].sudo().search(domain, limit=1)

    def _create(self, value):
        """Create refer"""
        # company_id = self.context_data.get("company_id")

        try:
            refer = (
                self.env["res.partner"]
                .with_user(SUPERUSER_ID)
                .create(
                    {
                        "name": value,
                        # "company_id": company_id,
                        "is_refer": True,
                    }
                )
            )
            _logger.info("Created refer: %s (ID: %s)", value, refer.id)
            return refer
        except Exception as e:
            _logger.error("Failed to create refer %s: %s", value, str(e))
            raise ValidationError(_("Failed to create refer: %s") % str(e))


class PatientCategoryCreationStrategy(BaseCreationStrategy):
    """Strategy for patient category creation"""

    def _search(self, value):
        """Search for existing record"""
        domain = [(self.field, "=ilike", value)]

        return self.env[self.model].sudo().search(domain, limit=1)

    def _create(self, value):
        """Create patient category"""
        try:
            category = self.env["res.partner.group"].with_user(SUPERUSER_ID).create({"name": value})
            _logger.info("Created patient category: %s (ID: %s)", value, category.id)
            return category
        except Exception as e:
            _logger.error("Failed to create patient category %s: %s", value, str(e))
            raise ValidationError(_("Failed to create patient category: %s") % str(e))


class OrderCreationStrategy(BaseCreationStrategy):
    """Strategy for sale order creation"""

    def _create(self, value):
        """Create sale order"""
        company_id = (
            self.env["res.company"].sudo().browse(self.context_data.get("company_id"))
        )
        # Add plan ID filter if the company uses facility code to determine prefix
        facility_id = (
            self.context_data.get("facility_id")
            if company_id.use_facility_code_to_determine_prefix
            else False
        )
        order_vals = {
            "name": f"{value}",
            "partner_id": self.context_data.get("patient_id"),
            "company_id": self.context_data.get("company_id"),
            "facility_id": facility_id,
            "visit_type": self.context_data.get("appointment_visit_type"),
            "state": "draft",
            "charm_invoice_id": self.context_data.get("invoice_id"),
            "date_order": self.context_data.get("invoice_date"),
            "charm_invoice_number": value,
            "charm_invoice_type": self.context_data.get("invoice_type"),
            "ehr_invoice_status": InvoiceStatus.get_internal_value(
                self.context_data.get("invoice_status")
            ),
        }

        if self.context_data.get("patient_category_id"):
            order_vals["partner_group_id"] = self.context_data.get(
                "patient_category_id"
            )

        if self.context_data.get("warehouse_id"):
            order_vals["warehouse_id"] = self.context_data.get("warehouse_id")

        try:
            order = self.env["sale.order"].with_user(SUPERUSER_ID).create(order_vals)
            _logger.info("Created sale order: CHARM-%s (ID: %s)", value, order.id)
            self.context_data["order_id"] = order.id
            return order
        except Exception as e:
            _logger.error("Failed to create sale order %s: %s", value, str(e))
            raise ValidationError(_("Failed to create sale order: %s") % str(e))


class CreationStrategyFactory:
    """Factory for creation strategies"""

    _strategies = {
        "res.partner.group": PatientCategoryCreationStrategy,
        "res.partner": PatientCreationStrategy,
        "res.partner.provider": ProviderCreationStrategy,
        "res.partner.refer": ReferCreationStrategy,
        "sale.order": OrderCreationStrategy,
    }

    @classmethod
    def get_strategy(cls, env, model, config, context_data=None):
        """Get appropriate creation strategy"""
        # Check if we have a specific strategy
        strategy_class = cls._strategies.get(model)

        if not strategy_class:
            # Default fallback for models without specific strategy
            class DefaultCreationStrategy(BaseCreationStrategy):
                def _create(self, value):
                    # Generic creation - try to create with basic fields
                    try:
                        record = (
                            self.env[self.model]
                            .with_user(SUPERUSER_ID)
                            .create(
                                {
                                    self.field: value,
                                    "company_id": self.context_data.get("company_id"),
                                }
                            )
                        )
                        _logger.info(
                            "Created %s: %s (ID: %s)", self.model, value, record.id
                        )
                        return record
                    except Exception as e:
                        _logger.error(
                            "Failed to create %s %s: %s", self.model, value, str(e)
                        )
                        raise ValidationError(
                            _("Failed to create %s: %s") % (self.model, str(e))
                        )

            strategy_class = DefaultCreationStrategy

        return strategy_class(env=env, config=config, context_data=context_data)


class CharmCreator:
    """Creator using strategy pattern - CREATION PHASE"""

    def __init__(self, env, context_data=None):
        self.env = env
        self.context_data = context_data or {}
        self.results = {}
        self.created_records = []

    def get_or_create(self, config, value, key=None):
        """
        Get existing record or create new one
        """
        if not value:
            return False

        try:
            if key:
                config = config.copy()
                config["_key"] = key

            # Get the appropriate creation strategy
            strategy = CreationStrategyFactory.get_strategy(
                self.env, config.get("model"), config, self.context_data
            )

            # Get or create
            result = strategy.get_or_create(value)

            if result:
                self.results[key or config.get("column")] = result
                if config.get("creation_rule") == CreationRule.CREATE_IF_NOT_FOUND:
                    self.created_records.append(
                        {
                            "key": key or config.get("column"),
                            "model": config.get("model"),
                            "record": result,
                        }
                    )

            return result

        except Exception as e:
            _logger.error("Creation error for %s: %s", key, str(e))
            raise
