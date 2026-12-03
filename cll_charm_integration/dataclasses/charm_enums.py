# models/charm_enums.py
from enum import Enum


class ValidationRule(Enum):
    """Validation rules - ONLY for validation phase"""

    REQUIRED = "required"  # Must exist, error if not found
    OPTIONAL = "optional"  # Optional, skip if not found


class CreationRule(Enum):
    """Creation rules - ONLY for creation phase"""

    CREATE_IF_NOT_FOUND = "create"  # Create if not found during creation
    DO_NOT_CREATE = "no_create"  # Must exist (no creation)


class CharmSearchColumns:
    """
    Search columns mapping with separate validation and creation rules
    """

    PATIENT_CATEGORY = {
        "column": "Patient Category",
        "field": "name",
        "model": "res.partner.group",
        "validation_rule": ValidationRule.OPTIONAL,
        "creation_rule": CreationRule.CREATE_IF_NOT_FOUND,
        "create_method": "_create_patient_category",
    }

    PATIENT = {
        "column": "Patient Record ID",
        "field": "ref",
        "model": "res.partner",
        "validation_rule": ValidationRule.OPTIONAL,
        "creation_rule": CreationRule.CREATE_IF_NOT_FOUND,
        "create_method": "_create_patient",
    }

    PROVIDER = {
        "column": "Provider Name",
        "field": "name",
        "model": "res.partner",
        "validation_rule": ValidationRule.OPTIONAL,
        "creation_rule": CreationRule.CREATE_IF_NOT_FOUND,
        "create_method": "_create_provider",
    }

    REFER = {
        "column": "Referred By",
        "field": "name",
        "model": "res.partner.refer",
        "validation_rule": ValidationRule.OPTIONAL,
        "creation_rule": CreationRule.CREATE_IF_NOT_FOUND,
        "create_method": "_create_refer",
    }

    PROVIDER = {
        "column": "Provider Name",
        "field": "name",
        "model": "res.partner.provider",
        "validation_rule": ValidationRule.OPTIONAL,
        "creation_rule": CreationRule.CREATE_IF_NOT_FOUND,
        "create_method": "_create_refer",
    }

    WAREHOUSE = {
        "column": "Facility Name",
        "field": "name",
        "model": "stock.warehouse",
        "validation_rule": ValidationRule.REQUIRED,
        "creation_rule": CreationRule.DO_NOT_CREATE,
        "create_method": None,
    }

    FACILITY_CODE = {
        "column": "Facility Code",
        "field": "code",
        "model": "res.facility",
        "validation_rule": ValidationRule.REQUIRED,
        "creation_rule": CreationRule.DO_NOT_CREATE,
        "create_method": None,
    }

    ANALYTIC = {
        "column": "Facility Resource",
        "field": "name",
        "model": "account.analytic.account",
        "validation_rule": ValidationRule.OPTIONAL,
        "creation_rule": CreationRule.DO_NOT_CREATE,
        "create_method": "_create_analytic",
    }

    ORDER_REF = {
        "column": "Invoice #",
        "field": "name",
        "model": "sale.order",
        "validation_rule": ValidationRule.OPTIONAL,
        "creation_rule": CreationRule.CREATE_IF_NOT_FOUND,
        "create_method": "_create_order",
    }

    PROCEDURE = {
        "column": "Procedure Code",
        "field": "default_code",
        "model": "product.product",
        "validation_rule": ValidationRule.REQUIRED,
        "creation_rule": CreationRule.DO_NOT_CREATE,
        "create_method": None,
    }

    PRODUCT = {
        "column": "Product ID",
        "field": "default_code",
        "model": "product.product",
        "validation_rule": ValidationRule.REQUIRED,
        "creation_rule": CreationRule.DO_NOT_CREATE,
        "create_method": None,
    }

    LAB = {
        "column": "Lab Code",
        "field": "default_code",
        "model": "product.product",
        "validation_rule": ValidationRule.REQUIRED,
        "creation_rule": CreationRule.DO_NOT_CREATE,
        "create_method": None,
    }

    LOT = {
        "column": "Batch No",
        "field": "name",
        "model": "stock.lot",
        "validation_rule": ValidationRule.REQUIRED,
        "creation_rule": CreationRule.DO_NOT_CREATE,
    }

    @classmethod
    def get_columns(cls):
        """Get all column mappings"""
        return {
            "WAREHOUSE": cls.WAREHOUSE,
            "FACILITY_CODE": cls.FACILITY_CODE,
            "PATIENT_CATEGORY": cls.PATIENT_CATEGORY,
            "PATIENT": cls.PATIENT,
            "PROVIDER": cls.PROVIDER,
            "REFER": cls.REFER,
            "ANALYTIC": cls.ANALYTIC,
            "ORDER_REF": cls.ORDER_REF,
            "PROCEDURE": cls.PROCEDURE,
            "PRODUCT": cls.PRODUCT,
            "LAB": cls.LAB,
            "LOT": cls.LOT,
        }

    @classmethod
    def get_required_models(cls):
        """Get models that must exist for validation"""
        return {
            name: config
            for name, config in cls.get_columns().items()
            if config.get("validation_rule") == ValidationRule.REQUIRED
        }

    @classmethod
    def get_create_models(cls):
        """Get models that can be created if not found"""
        return {
            name: config
            for name, config in cls.get_columns().items()
            if config.get("creation_rule") == CreationRule.CREATE_IF_NOT_FOUND
        }
