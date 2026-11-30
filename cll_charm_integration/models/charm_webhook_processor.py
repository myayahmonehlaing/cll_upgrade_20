# pylint: disable=abstract-method,broad-exception-caught,import-error
# pylint: disable=protected-access,too-many-arguments,too-many-lines
# pylint: disable=too-many-locals,too-many-positional-arguments
# pylint: disable=too-many-return-statements
"""Process CharmHealth invoice webhooks and create matching sale orders."""
import json
import logging
import traceback
from datetime import datetime, timedelta

from odoo import SUPERUSER_ID, _, fields, models
from odoo.addons.cll_sale_import.dataclasses.datamodels import (InvoiceStatus,
                                                                VisitType)
from odoo.addons.cll_sale_import.models.helper_functions import parse_date
from odoo.exceptions import ValidationError

from ..dataclasses.charm_enums import CharmSearchColumns
from .charm_creation_strategies import CharmCreator
from .charm_validation_strategies import CharmValidator

_logger = logging.getLogger(__name__)


class CharmWebhookProcessor(models.Model):
    """Coordinate validation and creation for CharmHealth invoice events."""

    _name = "charm.webhook.processor"
    _description = "Charm Webhook Processor"

    def process_webhook_log(self, webhook_log_id):
        """Main processor for webhook logs - called by queue job"""
        webhook_log = self.env["charm.webhook.log"].browse(webhook_log_id)

        if not webhook_log:
            return False

        if webhook_log.state not in ("received", "retry"):
            return False

        try:
            # Step 1: Update status to fetching
            webhook_log.write(
                {"state": "fetching", "retry_count": webhook_log.retry_count + 1}
            )

            # # Step 2: Fetch full invoice from Charm API
            full_invoice, message = self._fetch_full_invoice(webhook_log.invoice_id)

            if message:
                webhook_log.write(
                    {
                        "state": "failed",
                        "error_message": (
                            "Failed to fetch full invoice from Charm API"
                            if not full_invoice
                            else message
                        ),
                        "processed_at": fields.Datetime.now(),
                        "full_invoice_response": json.dumps(full_invoice, indent=2),
                        "full_invoice_fetched_at": fields.Datetime.now(),
                    }
                )
                return False

            # # Step 3: Save full response
            webhook_log.write(
                {
                    "full_invoice_response": json.dumps(full_invoice, indent=2),
                    "full_invoice_fetched_at": fields.Datetime.now(),
                    "state": "validating",
                }
            )

            # Step 4: VALIDATE DATA - # PHASE 1: VALIDATION (NO creation)
            validation_result = self._validate_invoice_data(webhook_log, full_invoice)

            if validation_result.get("has_errors"):
                # Save validation errors and mark as validation_failed
                webhook_log.write(
                    {
                        "state": "validation_failed",
                        "validation_errors": json.dumps(
                            validation_result.get("errors", []), indent=2
                        ),
                        "error_summary": validation_result.get("summary", ""),
                        "validated_at": fields.Datetime.now(),
                    }
                )
                _logger.warning(
                    "Webhook %s validation failed: %s",
                    webhook_log.id,
                    validation_result.get("summary"),
                )

                # Schedule daily retry
                # webhook_log._schedule_daily_retry()
                return False

            # Phase 2 creates missing records after validation succeeds.
            webhook_log.write(
                {"state": "processing", "validated_at": fields.Datetime.now()}
            )

            # Check if invoice is a package - skip creation
            if full_invoice.get('is_package_invoice') == 'true' or full_invoice.get('is_package_applied') == 'true':
                webhook_log.write({
                    'state': 'success',
                    'notes': f"Invoice {full_invoice.get('invoice_number')} is a package invoice. Skipped sale order creation.",
                    'processed_at': fields.Datetime.now()
                })
                return True

            # Step 6: Process based on action
            if webhook_log.action == "Invoice.Cancel":
                return self._handle_invoice_cancel(webhook_log, full_invoice)

            if webhook_log.action in ("Invoice.Paid"):
                return self._handle_invoice_paid(webhook_log, full_invoice, validation_result)

            result = self._create_sale_order(
                webhook_log, full_invoice, validation_result
            )

            if result:
                webhook_log.write(
                    {
                        "state": "success",
                        "sale_order_id": result.id,
                        "processed_at": fields.Datetime.now(),
                        "validation_errors": False,
                        "error_summary": False,
                    }
                )
                # Update order status
                self._update_order_status(
                    result, full_invoice.get("invoice_status", "")
                )
                return True

            return False

        except Exception as error:
            _logger.exception(
                "Error processing webhook %s: %s", webhook_log.id, error
            )
            webhook_log.write(
                {
                    "state": "failed",
                    "error_message": str(error),
                    "error_traceback": self._get_traceback(),
                    "processed_at": fields.Datetime.now(),
                }
            )

            # Schedule daily retry if not exceeding max retries
            if webhook_log.retry_count < webhook_log.max_retry:
                webhook_log._schedule_daily_retry()

            return False

    def _schedule_daily_retry(self, webhook_log):
        """Schedule daily retry for failed validation"""
        if webhook_log.retry_count < webhook_log.max_retry:
            # Schedule retry at midnight
            tomorrow = datetime.now() + timedelta(days=1)
            next_retry = tomorrow.replace(hour=0, minute=5, second=0)

            webhook_log.write(
                {
                    "state": "retry",
                    "next_retry_at": next_retry,
                    "notes": (
                        f"Daily retry scheduled at {next_retry} "
                        f"(attempt {webhook_log.retry_count + 1}/"
                        f"{webhook_log.max_retry})"
                    ),
                }
            )
            _logger.info(
                "Daily retry scheduled for webhook %s at %s",
                webhook_log.id,
                next_retry,
            )
        else:
            webhook_log.write(
                {
                    "state": "failed",
                    "notes": (
                        f"Max retries ({webhook_log.max_retry}) exceeded. "
                        "Manual intervention required."
                    ),
                }
            )
            _logger.error(
                "Webhook %s failed after %s attempts",
                webhook_log.id,
                webhook_log.retry_count,
            )

    def _fetch_patient_from_charm(self, record_id):
        """
        Fetch patient details from CharmHealth API using record_id
        Uses the patient list API which returns category as string

        Args:
            record_id (str): Patient record ID from webhook
            facility_id (str): Facility ID (optional)

        Returns:
            dict: Patient data from CharmHealth with category
        """
        try:
            api_client = self.env["charm.api.client"]
            patient = api_client.get_patient_by_record_id(record_id)
            return patient
        except Exception as error:
            _logger.exception("Failed to fetch patient from Charm: %s", error)
            return None

    def _fetch_appointment_from_charm(self, encounter_id, facility_id=None):
        """
        Fetch appointment details from CharmHealth API using encounter_id
        Called ONLY during creation phase when encounter_id exists
        """
        try:
            api_client = self.env["charm.api.client"]
            appointment = api_client.get_appointment_by_encounter_id(
                encounter_id, facility_id
            )
            return appointment
        except Exception as error:
            _logger.exception("Failed to fetch appointment from Charm: %s", error)
            return None

    def _validate_invoice_data(self, webhook_log, full_invoice):
        """Validate invoice references without creating records."""
        errors = []
        validation_results = {}
        context_data = self._prepare_context_data(full_invoice)
        validator = CharmValidator(self.env, context_data)
        products_to_process = self._get_required_products(full_invoice)

        for key, config in CharmSearchColumns.get_required_models().items():
            if key == "FACILITY_CODE":
                self._validate_facility(
                    webhook_log,
                    full_invoice,
                    validator,
                    config,
                    validation_results,
                    errors,
                )
            elif key == "LOT":
                self._validate_lots(
                    validator,
                    config,
                    products_to_process.get("PRODUCT", []),
                    validation_results,
                    context_data,
                    errors,
                )
            elif key in products_to_process:
                self._validate_products(
                    validator,
                    config,
                    key,
                    products_to_process[key],
                    validation_results,
                    context_data,
                    errors,
                )
            else:
                self._validate_invoice_value(
                    full_invoice, validator, config, key, validation_results, errors
                )

        self._validate_create_models(full_invoice, validator, validation_results)
        self._validate_facility_sync(validation_results, errors)

        return {
            "has_errors": bool(errors),
            "errors": errors,
            "validation_results": validation_results,
            "context_data": context_data,
            "summary": "\n".join(error["error"] for error in errors[:10])
            + ("\n... and more errors" if len(errors) > 10 else ""),
        }

    def _validate_facility(
        self, webhook_log, full_invoice, validator, config, results, errors
    ):
        """Validate the required facility and persist it on the webhook log."""
        key = "FACILITY_CODE"
        value = self._get_value_from_invoice(full_invoice, key)
        if not value:
            errors.append(
                {"field": key, "value": None, "error": f"{key} is required"}
            )
            return
        try:
            facility = validator.validate(config, value, key)
            if facility:
                results[key] = facility
                webhook_log.write(
                    {"facility_id": facility.id, "company_id": facility.company_id.id}
                )
        except ValidationError as error:
            errors.append({"field": key, "value": value, "error": str(error)})

    @staticmethod
    def _set_product_context(context_data, product, tracking=False):
        """Put the current product into the shared validator context."""
        context_data.update(
            {
                "product": product,
                "product_id": product.id,
                "product_tracking": tracking,
            }
        )

    def _validate_lots(
        self, validator, config, products, results, context_data, errors
    ):
        """Validate lots for previously validated stock products."""
        for index, product_data in enumerate(products):
            field = f"LOT_{index}"
            lot_value = product_data.get("lot")
            product = results.get(f"PRODUCT_{index}")
            if product:
                self._set_product_context(context_data, product, tracking=True)
                validator.context_data = context_data
            if lot_value:
                try:
                    lot = validator.validate(config, lot_value, field)
                    if lot:
                        results[field] = lot
                except ValidationError as error:
                    errors.append(
                        {"field": field, "value": lot_value, "error": str(error)}
                    )
            elif product and product.product_tmpl_id.tracking != "none":
                errors.append(
                    {
                        "field": field,
                        "value": None,
                        "error": (
                            "Lot/Batch No is required for product "
                            f"'{product.display_name}' (tracking enabled)"
                        ),
                    }
                )

    def _validate_products(
        self, validator, config, key, products, results, context_data, errors
    ):
        """Validate all invoice items belonging to one product category."""
        for index, product_data in enumerate(products):
            value = product_data.get("code")
            if not value:
                continue
            field = f"{key}_{index}"
            context_data["product_name"] = product_data.get("name", "")
            validator.context_data = context_data
            try:
                product = validator.validate(config, value, field)
                if not product:
                    continue
                results[field] = product
                tracking = (
                    key == "PRODUCT"
                    and product.product_tmpl_id.tracking != "none"
                )
                self._set_product_context(context_data, product, tracking)
                if key == "LAB":
                    context_data["expiry_date"] = product_data.get("expiry_date", "")
            except ValidationError as error:
                errors.append({"field": field, "value": value, "error": str(error)})

    def _validate_invoice_value(
        self, full_invoice, validator, config, key, results, errors
    ):
        """Validate a single configured value from an invoice."""
        value = self._get_value_from_invoice(full_invoice, key)
        if not value:
            return
        try:
            result = validator.validate(config, value, key)
            if result:
                results[key] = result
        except ValidationError as error:
            errors.append({"field": key, "value": value, "error": str(error)})

    def _validate_create_models(self, full_invoice, validator, results):
        """Record which optional references need creation in phase two."""
        for key, config in CharmSearchColumns.get_create_models().items():
            value = self._get_value_from_invoice(full_invoice, key)
            if not value:
                continue
            try:
                result = validator.validate(config, value, key)
                if result:
                    results[key] = result
                else:
                    results[f"{key}_not_found"] = True
            except ValidationError:
                _logger.info(
                    "%s '%s' not found; it will be created in phase two", key, value
                )
                results[f"{key}_not_found"] = True

    @staticmethod
    def _validate_facility_sync(results, errors):
        """Require explicit synchronization for the resolved facility."""
        facility = results.get("FACILITY_CODE")
        if facility and not facility.is_sync:
            errors.append(
                {
                    "field": "FACILITY_CODE",
                    "value": facility.code,
                    "error": (
                        f"Facility '{facility.code}' exists but sync is not enabled. "
                        "Please enable 'is_sync' for this facility in Odoo."
                    ),
                }
            )

    def _prepare_context_data(self, full_invoice):
        """Prepare context data for validation"""
        return {
            # 'company_id': self.env.company.id,
            "patient_details": full_invoice.get("patient_details", {}),
            "facility_name": full_invoice.get("facility_details", {}).get(
                "facility_name"
            ),
            "facility_id": full_invoice.get("facility_details", {}).get("facility_id"),
            "invoice_number": full_invoice.get("invoice_number"),
            "invoice_id": full_invoice.get("invoice_id"),
            "invoice_date": parse_date(full_invoice.get("invoice_date")),
            "invoice_status": full_invoice.get("invoice_status"),
            "invoice_type": full_invoice.get("invoice_type")
        }

    def _get_value_from_invoice(self, full_invoice, column_name):
        """Extract value from invoice based on column name"""
        mapping = {
            "WAREHOUSE": full_invoice.get("facility_details", {}).get("facility_name"),
            "PATIENT_CATEGORY": None,
            "PATIENT": full_invoice.get("patient_details", {}).get("patient_record_id"),
            "PROVIDER": full_invoice.get("invoice_provider_name"),
            "REFER": full_invoice.get("referral_provider_name"),
            "FACILITY_CODE": full_invoice.get("facility_details", {}).get(
                "facility_code"
            ),
            "ANALYTIC": None,
            "ORDER_REF": full_invoice.get("invoice_number"),
            "LOT": None,
        }
        return mapping.get(column_name)

    def _get_required_products(self, full_invoice):
        """Get all required products (procedures, products, labs)"""
        return {
            "PROCEDURE": [
                {
                    "code": p.get("code_number"),
                    "name": p.get("item_name"),
                    "lot": None,
                    "facility_resource": p.get("facility_resource", ""),
                }
                for p in full_invoice.get("procedures", [])
                if p.get("code_number")
            ],
            "PRODUCT": [
                {
                    "code": p.get("product_id_display"),
                    "name": p.get("item_name"),
                    "lot": p.get("batch_number", ""),
                    "facility_resource": p.get("facility_resource", ""),
                    "expiry_date": p.get("expiry_date", ""),
                }
                for p in full_invoice.get("products", [])
                if p.get("product_id_display")
            ],
            "LAB": [
                {
                    "code": l.get("code_number"),
                    "name": l.get("item_name"),
                    "lot": None,
                    "facility_resource": l.get("facility_resource", ""),
                }
                for l in full_invoice.get("labs", [])
                if l.get("code_number")
            ],
        }

    def _fetch_full_invoice(self, invoice_id):
        """Fetch full invoice details from CharmHealth API"""
        try:
            facility_message = ""
            # Use CharmAPIClient for authenticated requests
            api_client = self.env["charm.api.client"].sudo()

            # Get invoice from API
            full_invoice = api_client.get_invoice(invoice_id)

            if not full_invoice:
                _logger.error("Failed to fetch invoice %s from Charm API", invoice_id)
                return None, "Failed to fetch full invoice from Charm API"

            facility_code = full_invoice.get("facility_details", {}).get(
                "facility_code"
            )
            if facility_code:
                facility = (
                    self.env["res.facility"]
                    .sudo()
                    .search([("code", "=", facility_code)], limit=1)
                )

                if not facility:
                    _logger.error("Facility '%s' not found in Odoo", facility_code)
                    facility_message = f"Facility '{facility_code}' not found in Odoo"

                if facility and not facility.is_sync:
                    _logger.warning(
                        "Facility '%s' exists but is_sync=False", facility_code
                    )
                    facility_message = (
                        f"Facility '{facility_code}' exists but is_sync=False"
                    )

            return full_invoice, facility_message

        except Exception as error:
            _logger.exception("Failed to fetch invoice %s: %s", invoice_id, error)
            return None, str(error)

    def _handle_invoice_paid(self, webhook_log, full_invoice, validation_result):
        """Handle invoice paid event"""
        invoice_number = full_invoice.get("invoice_number")
        if not invoice_number:
            raise ValidationError(_("Invoice number is required for processing"))

        # Find existing order
        order = self.env["sale.order"].sudo().search(
                [
                    "|",
                    ("name", "=", invoice_number),
                    ("charm_invoice_number", "=", invoice_number),
                ],
                limit=1,
            )

        if not order:
            order = self._create_sale_order(webhook_log, full_invoice, validation_result)
        webhook_log.write({
            "state": "success",
            "sale_order_id": order.id,
            "processed_at": fields.Datetime.now(),
            "validation_errors": False,
            "error_summary": False
        })
        self._update_order_status(
                            order, full_invoice.get("invoice_status", "")
                        )
        return True

    def _handle_invoice_cancel(self, webhook_log, full_invoice):
        """Handle invoice cancellation"""
        invoice_number = full_invoice.get("invoice_number")

        if not invoice_number:
            raise ValidationError(_("Invoice number is required for cancellation"))

        # Find existing order
        order = (
            self.env["sale.order"]
            .sudo()
            .search(
                [
                    "|",
                    ("name", "=", invoice_number),
                    ("charm_invoice_number", "=", invoice_number),
                ],
                limit=1,
            )
        )

        if order:
            if order.state != "cancel":
                order.with_user(SUPERUSER_ID)._action_cancel()
            webhook_log.write(
                {"state": "success", "processed_at": fields.Datetime.now()}
            )
            self._update_order_status(
                order, full_invoice.get("invoice_status", "")
            )
            return True
        webhook_log.write(
            {
                "state": "failed",
                "error_message": f"Order {invoice_number} not found to cancel",
                "processed_at": fields.Datetime.now(),
            }
        )
        return False

    def _is_credit_note(self, webhook_log):
        return webhook_log.invoice_type == 'Credit Note'

    def _create_sale_order(self, webhook_log, full_invoice, validation_result):
        """Create missing references and build the sale order."""
        try:
            validation_results = validation_result.get("validation_results", {})
            context_data = validation_result.get("context_data", {})
            creator = CharmCreator(self.env, context_data)
            self._add_appointment_context(full_invoice, context_data)
            self._create_missing_records(
                full_invoice, creator, validation_results, context_data
            )

            patient = validation_results.get("PATIENT")
            facility = validation_results.get("FACILITY_CODE")
            provider = validation_results.get("PROVIDER")
            order = validation_results.get("ORDER_REF")
            refer = validation_results.get("REFER")
            if not patient:
                raise ValidationError(_("Patient is required"))
            if not facility:
                raise ValidationError(_("Facility is required"))

            facility_id = facility.id
            provider_id = provider.id if provider else False
            company_id = context_data.get("company_id")
            refer_id = refer.id if refer else False

            # Get or create order (already handled by creator)
            if not order:
                invoice_number = full_invoice.get(
                    "invoice_number", webhook_log.invoice_number
                )
                order_config = CharmSearchColumns.ORDER_REF
                order = creator.get_or_create(order_config, invoice_number, "ORDER_REF")

            if not order:
                raise ValidationError(_("Failed to create order"))

            if order.state != "draft":
                raise ValidationError(
                    _("Order %s is not in draft state; cannot update") % order.name
                )

            # Update webhook log
            webhook_log.write(
                {
                    "facility_id": facility_id,
                    "company_id": company_id,
                    "sale_order_id": order.id,
                }
            )
            credit_note = self._is_credit_note(webhook_log)
            # Create order lines
            line_vals_list = self._prepare_order_lines(
                full_invoice,
                order,
                company_id,
                validation_results,
                provider_id,
                refer_id,
                context_data,
                credit_note=credit_note
            )

            if line_vals_list:
                if validation_results.get("ORDER_REF"):
                    order.order_line.unlink()
                self.env["sale.order.line"].with_user(SUPERUSER_ID).sudo().create(line_vals_list)
                _logger.info(
                    "Added %s lines to order %s", len(line_vals_list), order.name
                )

            # # Create payments
            # if full_invoice.get('payments'):
            #     self._create_payments(webhook_log, full_invoice, order)

            _logger.info("Successfully created/updated sale order %s", order.name)
            return order

        except Exception as error:
            _logger.exception("Failed to create sale order: %s", error)
            raise ValidationError(
                _("Failed to create sale order: %s") % error
            ) from error

    def _add_appointment_context(self, full_invoice, context_data):
        """Enrich creation context with appointment details when available."""
        encounter_id = full_invoice.get("encounter_id")
        if not encounter_id:
            return
        appointment = self._fetch_appointment_from_charm(encounter_id)
        if not appointment:
            return
        context_data["appointment_data"] = appointment
        visit_type = appointment.get("visit_type")
        resource_name = appointment.get("resource_name")
        if visit_type:
            context_data["appointment_visit_type"] = VisitType.get_internal_value(
                visit_type
            )
            _logger.info("Appointment visit_type: %s", visit_type)
        if resource_name:
            context_data["appointment_resource_name"] = resource_name
            _logger.info("Appointment resource_name: %s", resource_name)
        if appointment.get("visit_type_id"):
            context_data["visit_type_id"] = appointment["visit_type_id"]

    def _create_missing_records(
        self, full_invoice, creator, validation_results, context_data
    ):
        """Create references which were absent during validation."""
        for key, config in CharmSearchColumns.get_create_models().items():
            if validation_results.get(key):
                continue
            value = self._get_creation_value(full_invoice, key, context_data)
            if not value:
                continue
            try:
                record = creator.get_or_create(config, value, key)
                if record:
                    validation_results[key] = record
                    self._update_creation_context(context_data, key, record)
            except Exception as error:
                _logger.exception("Failed to create %s: %s", key, error)
                raise ValidationError(
                    _("Failed to create %s: %s") % (key, error)
                ) from error

    def _get_creation_value(self, full_invoice, key, context_data):
        """Resolve a value used by a create-if-missing strategy."""
        if key != "PATIENT_CATEGORY":
            return self._get_value_from_invoice(full_invoice, key)
        patient_record_id = self._get_value_from_invoice(full_invoice, "PATIENT")
        if not patient_record_id:
            return None
        patient_data = self._fetch_patient_from_charm(patient_record_id)
        category_name = patient_data.get("category") if patient_data else None
        if category_name:
            context_data["charm_patient_category"] = category_name
            return category_name
        _logger.warning(
            "Patient %s has no category in CharmHealth API", patient_record_id
        )
        return None

    def _update_creation_context(self, context_data, key, record):
        """Update context data after creation"""
        mapping = {
            "PATIENT": ("patient_id", record.id),
            "PROVIDER": ("provider_id", record.id),
            "REFER": ("refer_id", record.id),
            "PATIENT_CATEGORY": ("patient_category_id", record.id),
            "ORDER_REF": ("order_id", record.id),
            "ANALYTIC": ("analytic_id", record.id),
        }

        if key in mapping:
            field, value = mapping[key]
            context_data[field] = value
            context_data["partner_id"] = context_data.get("patient_id")

    def _prepare_order_lines(
        self,
        full_invoice,
        order,
        company_id,
        validation_results,
        provider_id=None,
        refer_id=None,
        context_data=None,
        credit_note=False
    ):
        """Prepare order lines from validated products"""
        line_vals_list = []
        context_data = context_data or {}

        # Get appointment data for analytic distribution
        resource_name = context_data.get("appointment_resource_name")

        # Procedures
        for idx, procedure in enumerate(full_invoice.get("procedures", [])):
            product_key = f"PROCEDURE_{idx}"
            product = validation_results.get(product_key)
            if product:
                line_vals = self._prepare_procedure_line(
                    procedure,
                    order,
                    company_id,
                    provider_id,
                    refer_id,
                    product,
                    resource_name,
                    credit_note
                )
                if line_vals:
                    line_vals_list.append(line_vals)

        # Products
        for idx, product_data in enumerate(full_invoice.get("products", [])):
            product_key = f"PRODUCT_{idx}"
            product = validation_results.get(product_key)
            if product:
                line_vals = self._prepare_product_line(
                    product_data,
                    order,
                    company_id,
                    provider_id,
                    refer_id,
                    product,
                    resource_name,
                    credit_note
                )
                if line_vals:
                    line_vals_list.append(line_vals)

        # Labs
        for idx, lab in enumerate(full_invoice.get("labs", [])):
            product_key = f"LAB_{idx}"
            product = validation_results.get(product_key)
            if product:
                line_vals = self._prepare_lab_line(
                    lab,
                    order,
                    company_id,
                    provider_id,
                    refer_id,
                    product,
                    resource_name,
                    credit_note
                )
                if line_vals:
                    line_vals_list.append(line_vals)

        return line_vals_list

    def _prepare_procedure_line(
        self,
        procedure,
        order,
        company_id,
        provider_id=None,
        refer_id=None,
        product=None,
        resource_name=None,
        credit_note=False
    ):
        """Prepare procedure line with warehouse logic"""
        if not product:
            return None

        warehouse_id = order.warehouse_id.id if order.warehouse_id else None
        analytic_helper = self.env["charm.analytic.helper"]
        analytic_value = analytic_helper.get_analytic_value(
            val=resource_name,
            warehouse_id=warehouse_id,
            facility_id=order.facility_id.id if order.facility_id else False,
            product_tmpl_id=product.product_tmpl_id.id,
            company_id=company_id,
        )
        qty = float(procedure.get('item_quantity', 1))
        if credit_note:
            qty = -qty

        line_vals = {
            "order_id": order.id,
            "product_id": product.id,
            "product_template_id": product.product_tmpl_id.id,
            "product_uom": product.uom_id.id,
            "name": (
                f"{procedure.get('code_number', '')} - "
                f"{procedure.get('item_name', '')}"
            ),
            "product_uom_qty": qty,
            "price_unit": float(procedure.get("item_charge", 0)),
            "charm_item_id": procedure.get("item_id"),
            "company_id": company_id,
        }

        if analytic_value:
            line_vals["analytic_distribution"] = analytic_value

        # Get warehouse using sale center logic
        warehouse_data = {
            "warehouse_id": warehouse_id,
            "default_code": procedure.get("code_number"),
            "product_name": procedure.get("item_name"),
            "procedure_name": procedure.get("item_name"),
        }
        warehouse_id = self._get_warehouse_id(warehouse_data)
        if warehouse_id:
            line_vals["warehouse_id"] = warehouse_id

        if provider_id:
            line_vals["provider_id"] = provider_id

        if refer_id:
            line_vals["refer_id"] = refer_id

        discount_amount = float(procedure.get("discount_amount", 0))
        if discount_amount > 0:
            line_vals["ehr_discount"] = discount_amount

        return line_vals

    def _prepare_product_line(
        self,
        product_data,
        order,
        company_id,
        provider_id=None,
        refer_id=None,
        product=None,
        resource_name=None,
        credit_note=False
    ):
        """Prepare product line with warehouse logic"""
        if not product:
            return None

        # Get warehouse for analytic
        warehouse_id = order.warehouse_id.id if order.warehouse_id else None
        # Get analytic value using CSV import logic
        analytic_helper = self.env["charm.analytic.helper"]
        analytic_value = analytic_helper.get_analytic_value(
            val=resource_name,
            warehouse_id=warehouse_id,
            facility_id=order.facility_id.id if order.facility_id else False,
            product_tmpl_id=product.product_tmpl_id.id,
            company_id=company_id,
        )

        qty = float(product_data.get('item_quantity', 1))
        if credit_note:
            qty = -qty
        line_vals = {
            "order_id": order.id,
            "product_id": product.id,
            "product_template_id": product.product_tmpl_id.id,
            "product_uom": product.uom_id.id,
            "name": (
                f"{product_data.get('product_id_display', '')} - "
                f"{product_data.get('item_name', '')}"
            ),
            "product_uom_qty": qty,
            "price_unit": float(product_data.get("item_charge", 0)),
            "charm_item_id": product_data.get("item_id"),
            "company_id": company_id,
        }

        # Add analytic distribution if found
        if analytic_value:
            line_vals["analytic_distribution"] = analytic_value

        warehouse_data = {
            "warehouse_id": warehouse_id,
            "default_code": product_data.get("product_id_display"),
            "product_name": product_data.get("item_name"),
        }
        warehouse_id = self._get_warehouse_id(warehouse_data)
        if warehouse_id:
            line_vals["warehouse_id"] = warehouse_id

        # Add lot ONLY if product has tracking
        if product.product_tmpl_id.tracking != "none":
            if product_data.get("batch_number"):
                lot = (
                    self.env["stock.lot"]
                    .sudo()
                    .search(
                        [
                            ("name", "=", product_data.get("batch_number")),
                            ("product_id", "=", product.id),
                            ("company_id", "=", company_id),
                        ],
                        limit=1,
                    )
                )
                if lot:
                    line_vals["lot_id"] = lot.id

        if product_data.get("expiry_date"):
            line_vals["expired_date"] = parse_date(product_data.get("expiry_date"))

        if provider_id:
            line_vals["provider_id"] = provider_id

        if refer_id:
            line_vals["refer_id"] = refer_id

        discount_amount = float(product_data.get("discount_amount", 0))
        if discount_amount > 0:
            line_vals["ehr_discount"] = discount_amount

        return line_vals

    def _prepare_lab_line(
        self,
        lab_data,
        order,
        company_id,
        provider_id=None,
        refer_id=None,
        product=None,
        resource_name=None,
        credit_note=False
    ):
        """Prepare lab line with warehouse logic"""
        if not product:
            return None

        warehouse_id = order.warehouse_id.id if order.warehouse_id else None
        analytic_helper = self.env["charm.analytic.helper"]
        analytic_value = analytic_helper.get_analytic_value(
            val=resource_name,
            warehouse_id=warehouse_id,
            facility_id=order.facility_id.id if order.facility_id else False,
            product_tmpl_id=product.product_tmpl_id.id,
            company_id=company_id,
        )

        qty = float(lab_data.get('item_quantity', 1))
        if credit_note:
            qty = -qty
        line_vals = {
            "order_id": order.id,
            "product_id": product.id,
            "product_template_id": product.product_tmpl_id.id,
            "product_uom": product.uom_id.id,
            "name": (
                f"{lab_data.get('code_number', '')} - "
                f"{lab_data.get('item_name', '')}"
            ),
            "product_uom_qty": qty,
            "price_unit": float(lab_data.get("item_charge", 0)),
            "charm_item_id": lab_data.get("item_id"),
            "company_id": company_id,
        }

        if analytic_value:
            line_vals["analytic_distribution"] = analytic_value

        warehouse_data = {
            "warehouse_id": warehouse_id,
            "default_code": lab_data.get("code_number"),
            "product_name": lab_data.get("item_name"),
        }
        warehouse_id = self._get_warehouse_id(warehouse_data)
        if warehouse_id:
            line_vals["warehouse_id"] = warehouse_id

        if provider_id:
            line_vals["provider_id"] = provider_id

        if refer_id:
            line_vals["refer_id"] = refer_id

        discount_amount = float(lab_data.get("discount_amount", 0))
        if discount_amount > 0:
            line_vals["ehr_discount"] = discount_amount

        return line_vals

    def _get_warehouse_id(self, warehouse_data):
        """Get warehouse ID from sale center configuration"""
        warehouse_id = None
        if warehouse_data.get("warehouse_id"):
            center = self._get_sale_center(warehouse_data.get("warehouse_id"))
            if center:
                center_lines = (
                    self.env["sale.center.product.line"]
                    .sudo()
                    .search(
                        [
                            ("center_id", "=", center.id),
                            (
                                "product_code",
                                "=ilike",
                                warehouse_data.get("default_code", ""),
                            ),
                        ]
                    )
                )

                if len(center_lines) > 1:
                    product_name = warehouse_data.get(
                        "product_name", ""
                    ) or warehouse_data.get("procedure_name", "")
                    center_lines = center_lines.filtered(
                        lambda line: line.product_name == product_name
                    )

                if (
                    center_lines
                    and len(center_lines) == 1
                    and center_lines.warehouse_id
                ):
                    warehouse_id = center_lines.warehouse_id.id
                elif center.warehouse_id:
                    warehouse_id = center.warehouse_id.id

        return warehouse_id

    def _get_sale_center(self, warehouse_id):
        """Get sale center by warehouse"""
        return (
            self.env["sale.center"]
            .sudo()
            .search([("warehouse_id", "=", warehouse_id)], limit=1)
        )

    def _create_payments(self, webhook_log, full_invoice, sale_order):
        """Create payments in Odoo from invoice payment data"""
        payments = []

        invoice_payments = full_invoice.get("payments", [])

        if not invoice_payments:
            return payments

        for payment_data in invoice_payments:
            try:
                payment_amount = float(payment_data.get("payment_amount", 0))

                if payment_amount <= 0:
                    continue

                journal = self._get_payment_journal(
                    payment_data.get("payment_method", "Cash")
                )

                payment = (
                    self.env["account.payment"]
                    .sudo()
                    .create(
                        {
                            "partner_id": sale_order.partner_id.id,
                            "amount": payment_amount,
                            "payment_type": "inbound",
                            "partner_type": "customer",
                            "journal_id": journal.id,
                            "payment_method_id": self._get_payment_method(journal).id,
                            "ref": payment_data.get(
                                "receipt_number",
                                f"CHARM-{full_invoice.get('invoice_number')}",
                            ),
                            "charm_webhook_log_id": webhook_log.id,
                            "charm_payment_id": payment_data.get("payment_id"),
                            "charm_transaction_id": payment_data.get("transaction_id"),
                            "charm_receipt_number": payment_data.get("receipt_number"),
                            "charm_payment_method": payment_data.get("payment_method"),
                            "is_charm_payment": True,
                            "company_id": sale_order.company_id.id,
                            "state": "draft",
                        }
                    )
                )

                payment.action_post()

                if sale_order.invoice_ids:
                    sale_order.invoice_ids[0]._reconcile_payments()

                payments.append(payment)

            except Exception as error:
                _logger.exception("Failed to create payment: %s", error)
                continue

        if payments:
            webhook_log.write(
                {
                    "account_payment_ids": [(6, 0, [p.id for p in payments])],
                    "payment_ids": ",".join([str(p.id) for p in payments]),
                }
            )

        return payments

    def _get_payment_journal(self, payment_method):
        """Get or create payment journal"""
        journal_type = "bank"
        if payment_method.lower() in ["cash", "check"]:
            journal_type = "cash"

        journal = (
            self.env["account.journal"]
            .sudo()
            .search([("type", "=", journal_type)], limit=1)
        )

        if not journal:
            journal = (
                self.env["account.journal"]
                .sudo()
                .create(
                    {
                        "name": "Charm Health Payments",
                        "type": journal_type,
                        "code": "CHARM",
                    }
                )
            )

        return journal

    def _get_payment_method(self, journal):
        """Get payment method for journal"""
        payment_method = (
            self.env["account.payment.method"]
            .sudo()
            .search(
                [("payment_type", "=", "inbound"), ("journal_id", "=", journal.id)],
                limit=1,
            )
        )

        if not payment_method:
            payment_method = (
                self.env["account.payment.method"]
                .sudo()
                .search([("payment_type", "=", "inbound")], limit=1)
            )

        return payment_method

    def _update_order_status(self, order, invoice_status):
        """Update order status based on invoice status"""
        if not order:
            return

        status_mapping = {
            "Paid": "sale",
            "Partially Paid": "sale",
            "Add": "sale",
            "Unpaid": "sale",
            "Canceled": "cancel",
            "Draft": "draft",
        }

        new_state = status_mapping.get(invoice_status)

        if new_state and new_state != order.state:
            if new_state == "sale":
                order.action_confirm()
            elif new_state == "cancel":
                order.action_cancel()

        if order.ehr_invoice_status != InvoiceStatus.get_internal_value(invoice_status):
            order.sudo().update({
                'ehr_invoice_status' : InvoiceStatus.get_internal_value(invoice_status)
            })

    def _get_traceback(self):
        """Get formatted traceback"""
        return traceback.format_exc()

    def _test_api_connection(self):
        """
        Test the CharmHealth API connection
        """
        try:
            api_client = self.env["charm.api.client"]
            result = api_client.test_connection()
            _logger.info("API connection test result: %s", result)
            return result
        except Exception as error:
            _logger.exception("API connection test failed: %s", error)
            return {"status": "error", "message": str(error)}
