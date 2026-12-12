import base64
import io
import logging
import mimetypes
import tempfile

import pandas as pd
from pydantic import ValidationError

from odoo import SUPERUSER_ID, _, fields, models
from odoo.exceptions import UserError

from ..dataclasses.datamodels import (ColumnIndex, Columns, InvoiceStatus,
                                      PartOfPackage, SaleOrderLineData,
                                      SearchColumns, ValidateColumns,
                                      VisitType)
from ..models.helper_functions import (convert_int, handle_nan, parse_date, replace_value)
from ..models.strategy_model import (ColumnSearchStrategyFactory,
                                     StrategyFactory)

DEFAULT_ANALYTIC = "OPD"

EXCEL_MIMETYPES = [
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
]

CSV_MIMETYPES = ["text/csv"]


class ImportSaleOrderWizard(models.TransientModel):
    _name = "import.sale.order.wizard"
    _description = "Wizard to import sale orders from multiple Excel and CSV files"

    attachment_ids = fields.Many2many("ir.attachment", string="Files")

    def _process_excel(self, file_path, file_id, file_name, error_lines):
        try:
            df = pd.read_excel(file_path, header=2)  # Using third row as header
            df = df.where(pd.notnull(df), None)

            headers = df.columns.tolist()  # Collect headers as list
            relevant_columns = ValidateColumns.filter_keys(headers)
            self._collect_errors(df, error_lines, relevant_columns)
            self.env["import.sale.order"].create({"file_data": file_id})
        except Exception as e:
            raise UserError(f"Error while reading the Excel file {file_name}: {str(e)}")

    def _process_csv(self, file_path, file_id, file_name, error_lines):
        try:
            df = pd.read_csv(file_path, header=2, keep_default_na=False)  # Using third row as header
            df = df.where(pd.notnull(df), None)

            headers = df.columns.tolist()  # Collect headers as list
            relevant_columns = ValidateColumns.filter_keys(headers)
            self._collect_errors(df, error_lines, relevant_columns)
            self.env["import.sale.order"].create({"file_data": file_id})
        except Exception as e:
            raise UserError(f"Error while reading the CSV file {file_name}: {str(e)}")

    def _collect_errors(self, df, error_lines, headers):
        df = df.iloc[:-1]  # Exclude last row
        df = df.where(pd.notnull(df), None)

        for index, row in df.iterrows():
            row_data = row.fillna("").to_dict()  # Convert row to dictionary
            column_dict = ValidateColumns.to_dict()

            verified_data = self.verify_data(column_dict, row_data, headers)
            for _, value in verified_data["invalid"].items():
                error_lines.append(
                    (index + 4, value)
                )  # Add 4 to adjust for header and index starting from 0

    def _verify_column(self, file_column, field, model, data, data_dict):
        validator = getattr(self, "search_valid", None)
        if validator:
            data = convert_int(data) if model == ValidateColumns.PRODUCT.x_model() or (model == ValidateColumns.LOT.x_model() and isinstance(data, float)) else data
            return validator(
                model=model,
                domain=self.get_domain(field_name=field, field_value=data),
                data=data_dict,
            )
        else:
            raise NotImplementedError(
                _("The function to verify %s has not been implemented.", file_column)
            )

    def verify_data(self, column_dict, row_data, headers):
        valid_data = {}
        invalid_data = {}
        
        for column in headers:

            result = self._verify_column(
                file_column=column_dict[column][ColumnIndex.COL.value],
                field=column_dict[column][ColumnIndex.FIELD.value],
                model=column_dict[column][ColumnIndex.MODEL.value],
                data=row_data.get(column_dict[column][ColumnIndex.COL.value]),
                data_dict=row_data,
            )
            if result:
                valid_data[column] = row_data.get(
                    column_dict[column][ColumnIndex.COL.value]
                )
            else:
                invalid_data[column] = row_data.get(
                    column_dict[column][ColumnIndex.COL.value]
                )
        return {"valid": valid_data, "invalid": invalid_data}

    def _get_extra_domain(self, product):
        return self.get_domain(
            field_name="product_id", operator="=", field_value=product.id
        )

    @staticmethod
    def get_domain(field_name, field_value, operator="=ilike"):
        return [(field_name, operator, field_value)]

    @staticmethod
    def get_center_line_domain(center_id : int) -> tuple[list]:
        return [
            ('center_id', '=', center_id)
        ]

    @staticmethod
    def get_center_domain(warehouse_id: int, company_id : int) -> tuple[list]:
        return [
            ('warehouse_id', '=', warehouse_id),
            ('company_id', '=', company_id)
        ]

    def get_center_line(self, domain)-> models.Model:
        return self.env['sale.center.product.line'].with_user(SUPERUSER_ID).search(domain, order='create_date DESC')

    def get_sale_center(self, domain)-> models.Model:
        return self.env['sale.center'].with_user(SUPERUSER_ID).search(domain, order='create_date DESC', limit=1)

    def search_valid(self, model: str, domain: list, data: dict = {}) -> models.Model:
        """
        Validates and searches for a record based on the model, domain, and data provided.

        Args:
            model (str): The model to search.
            domain (list): The domain filters to apply.
            data (dict): Additional data for validation.

        Returns:
            models.Model: The found record or an empty recordset.
        """
        if model == ValidateColumns.PRODUCT.x_model():
            return self._search_product(model, data)

         # Check if the model is a lot and the product type is not tracked
        elif model == ValidateColumns.LOT.x_model():
            return self._search_lot(model, domain, data)

        # Check if the model is a facility code and the company uses facility codes to determine prefixes
        elif model == ValidateColumns.FACILITY_CODE.x_model() and not self.env.company.use_facility_code_to_determine_prefix:
            return True

        elif model == SearchColumns.ORDER_REF.x_model():
            return self._search_order(model, domain)

        # Default fallback for other models
        return self.env[model].search(domain, limit=1)

    def _search_order(self, model: str, domain: list) -> models.Model:
        """
        Searches for a sale order based on the provided data.
        In order to prevent confirmed sale order added new order lines, only draft and sent states are considered.

        Args:
            model (str): The model to search.
            domain (list): The domain filters to apply.
            data (dict): Additional data for validation.
        Returns:
            models.Model: The found sale order or an empty recordset.
        """
        domain.extend(self.get_domain(field_name="state", operator="in", field_value=["draft", "sent"]))
        return self.env[model].search(domain, limit=1)

    def _search_product(self, model: str, data: dict) -> models.Model:
        """
        Searches for a product based on the provided data.

        Args:
            model (str): The model to search.
            domain (list): The domain filters to apply.
            data (dict): Additional data for validation.

        Returns:
            models.Model: The found product or an empty recordset.
        """
        default_code = self._get_default_code(data, ValidateColumns.PRODUCT.x_name(), ValidateColumns.PROCEDURE.x_name())
        return self._find_product_by_code(default_code, data) if default_code else self.env[model]

    def _search_lot(self, model: str, domain: list, data: dict) -> models.Model:
        """
        Searches for a lot based on the provided data.

        Args:
            model (str): The model to search.
            domain (list): The domain filters to apply.
            data (dict): Additional data for validation.

        Returns:
            models.Model: The found lot or an empty recordset.
        """
        product = self._search_product(model=ValidateColumns.PRODUCT.x_name(), data=data)

        if product:
            if product.product_tmpl_id.tracking == 'none':
                return True

            extra_domain = self._get_extra_domain(product)
            if extra_domain:
                domain.extend(extra_domain)

        return self.env[model].search(domain, limit=1)

    def _match_by_name(self, records, data, field_name):
        """Filter records by matching name with procedure or product description."""
        target_name = data.get(Columns.PROCEDURE_DESCRIPTION.value) or data.get(Columns.PRODUCT_DESCRIPTION.value)
        return records.filtered(lambda rec: getattr(rec, field_name) == target_name.strip())

    def _find_product_by_code(self, default_code: str, data: dict) -> models.Model:
        """
        Finds a product using the default code and fallback logic.

        Args:
            default_code (str): The product code to match.
            data (dict): Additional data for validation.

        Returns:
            models.Model: The found product or an empty recordset.
        """
        product_id = False
        products = self.env[ValidateColumns.PRODUCT.x_model()].search([
            (ValidateColumns.PRODUCT.x_value(), "=ilike", default_code)
        ])
        if products:
            if len(products) == 1:
                product_id = products
            elif len(products) > 1:
                matched = self._match_by_name(products, data, 'name')
                if matched and len(matched) == 1:
                    product_id = matched

        if self.env.company.right_sale:
            product_id = False
            center_lines = self._get_center_line(default_code, data)
            if center_lines:
                product_id = center_lines.product_id
        return product_id


    def _get_default_code(self, data: dict, *keys: str) -> str:
        """
        Extracts and converts the default code from the provided data.

        Args:
            data (dict): The data dictionary.
            keys (list): The keys to extract.

        Returns:
            str: The converted default code, or None if not found.
        """
        code = next((str(data.get(key)) for key in keys if data.get(key)), None)
        return convert_int(code) if code and isinstance(code, float) else code

    def _get_center_line(self, default_code: str, data: dict) -> models.Model:
        """
        Retrieves the center line based on product code and warehouse.

        Args:
            default_code (str): The product code to match.
            data (dict): The data dictionary containing warehouse information.

        Returns:
            models.Model: The found center line or an empty recordset.
        """
        center_id = self.get_sale_center(
            domain=self.get_center_domain(
                warehouse_id=self.env[ValidateColumns.WAREHOUSE.x_model()].search(
                    self.get_domain(
                        field_name=ValidateColumns.WAREHOUSE.x_value(),
                        field_value=data.get(ValidateColumns.WAREHOUSE.x_name())
                    )
                ).id,
                company_id=self.env.company.id)
        )
        center_line_ids = self.get_center_line(domain=[
            ('product_code', '=ilike', default_code),
            ('center_id', '=', center_id.id)
        ])
        if center_line_ids:
            if len(center_line_ids) == 1:
                return center_line_ids
            matched = self._match_by_name(center_line_ids, data, 'product_name')
            if matched and len(matched) == 1:
                return matched
        return self.env['sale.center.product.line']

    def create_data(self, model, vals) -> models.Model:
        return self.env[model].sudo().create(vals.__dict__)

    def search_column(self, column, data_dict) -> models.Model:
        strategy = ColumnSearchStrategyFactory.get_strategy(column)
        return strategy.search(self.env, column, data_dict)

    def prepare_order_values(self, data_dict: dict) -> dict:
        """Prepares order values for a sale order.

        Args:
            data_dict (dict): The dictionary containing data for the order.

        Returns:
            dict: The prepared order values.
        """
        date_order = None
        # Parse the date
        if data_dict.get(Columns.DATE.value):
            date_order = parse_date(data_dict.get(Columns.DATE.value))
        elif data_dict.get(Columns.DISPENSED_DATE.value):
            date_order = parse_date(data_dict.get(Columns.DISPENSED_DATE.value))

        # Handle NaN values for refer_specific
        refer_specific = replace_value(handle_nan(data_dict.get(Columns.REFER_SPECIFIC.value)))

        # Prepare and return the order values
        return {
            "name": data_dict.get(SearchColumns.ORDER_REF.x_name()),
            "date_order": date_order,
            "refer_specific": refer_specific,
            "visit_type": VisitType.get_internal_value(
                data_dict.get(Columns.VISIT.value)
            ),
            "ehr_invoice_status": InvoiceStatus.get_internal_value(
                data_dict.get(Columns.INVOICE_STATUS.value)
            ),
        }

    def _get_tax_ids(self, values: dict) -> list:
        tax_ids = []
        if values.get(Columns.TAX.value):
            if ";" in values.get(Columns.TAX.value):
                tax_names = values.get(Columns.TAX.value).split(";")
                for name in tax_names:
                    tax = self.env["account.tax"].search([("name", "=", name)])
                    for t in tax:
                        tax_ids.append(t)

            elif "," in values.get(Columns.TAX.value):
                tax_names = values.get(Columns.TAX.value).split(",")
                for name in tax_names:
                    tax = self.env["account.tax"].search([("name", "=", name)])
                    for t in tax:
                        tax_ids.append(t)
            else:
                tax_names = values.get(Columns.TAX.value).split(",")
                tax = self.env["account.tax"].search([("name", "=", tax_names)])
                for t in tax:
                    tax_ids.append(t)
        return tax_ids

    def _get_discount_amount(self, values: dict):
        discount = values.get(Columns.DISCOUNT.value)
        total = values.get(Columns.TOTAL.value)
        if discount:
            if isinstance(discount, float) and discount < 100.00:
                return discount
            elif total:
                return (discount / total) * 100
        return None

    def get_center_warehouse_line(self, center_id: models.Model, data: dict) -> models.Model:
        return self.get_center_line(domain=self.get_center_line_domain(center_id=center_id.id)\
            + self.get_domain(
                field_name='product_code',
                field_value=self._get_default_code(data, ValidateColumns.PRODUCT.x_name(), ValidateColumns.PROCEDURE.x_name())
            )
            )

    def _get_warehouse_id(self, order_vals: dict, line_vals: dict, data: dict) -> models.Model:
        center_id = self.get_sale_center(
            domain=self.get_center_domain(
                warehouse_id=self.env[ValidateColumns.WAREHOUSE.x_model()].browse(order_vals.get('warehouse_id')).id,
                company_id=self.env.company.id)
        )
        center_line_ids = self.get_center_warehouse_line(center_id=center_id, data=data) if center_id else False
        if center_line_ids and len(center_line_ids) > 1:
            center_line_ids = center_line_ids.filtered(lambda line: line.product_name == data.get(Columns.PRODUCT_DESCRIPTION.value) or line.product_name == data.get(Columns.PROCEDURE_DESCRIPTION.value))
        return center_line_ids.warehouse_id.id if center_line_ids and len(center_line_ids) == 1 and center_line_ids.warehouse_id else center_id.warehouse_id.id if center_id else None

    def _prepare_line_values(self, data_dict: dict, order_vals: dict, line_vals: dict) -> dict:
        """Prepares order line values for a sale order.

        Args:
            data_dict (dict): The dictionary containing data for the order.

        Returns:
            dict: The prepared order values.
        """
        # Parse the date
        expired_date = parse_date(data_dict.get(Columns.EXPIRY_DATE.value)) if data_dict.get(Columns.EXPIRY_DATE.value) else None
        return {
            "name": data_dict.get(Columns.PRODUCT_DESCRIPTION.value)
            or data_dict.get(Columns.PROCEDURE_DESCRIPTION.value),
            "price_unit": data_dict.get(Columns.RETAIL_PRICE.value)
            or float(data_dict.get(Columns.PRICE_UNIT.value)) or data_dict.get(Columns.PRORATE_CHARGE.value),
            "product_uom_qty": data_dict.get(Columns.QUANTITY.value)
            or data_dict.get(Columns.DISPENSED_QTY.value),
            # 'tax_id' : [( fields.Command.link(tax.id) for tax in self._get_tax_ids(values=data_dict))],
            "expired_date": expired_date,
            "is_product_part": PartOfPackage.get_internal_value(
                data_dict.get(Columns.IS_PART.value)
            ),
            "display_type": "line_section",
            # "discount": self._get_discount_amount(values=data_dict),
            "ehr_discount": data_dict.get(Columns.DISCOUNT.value),
            "warehouse_id": self._get_warehouse_id(order_vals=order_vals, line_vals=line_vals, data=data_dict)
        }

    def get_ssp_company(self):
        """
        Retrieve the SSP company using the SUPERUSER context.
        """
        return self.env['res.company'].with_user(SUPERUSER_ID).search([('name', 'like', 'SSP')], limit=1)

    def get_primary_company(self):
        """
        Retrieve the Primary company using the SUPERUSER context.
        """
        return self.env['res.company'].with_user(SUPERUSER_ID).search([('name', 'like', 'Primary')], limit=1)

    def get_plan_id_by_warehouse(self, warehouse_id: int) -> models.Model:
        """
        Retrieve the plan ID by the warehouse ID.
        """
        plan_name = self.env[ValidateColumns.WAREHOUSE.x_model()].browse(warehouse_id).name
        return self.env['account.analytic.plan'].search([('name', '=ilike', plan_name)])

    def get_plan_id_by_facility(self, facility_id: int):
        """
        Retrieve the plan ID by the facility ID.
        """
        return self.env['account.analytic.plan'].search([('facility_id', '=', facility_id)])

    def get_product_category_id(self, product_tmpl_id: int) -> models.Model:
        """
        Retrieve the product category ID for a given product template.
        """
        product = self.env['product.template'].with_user(SUPERUSER_ID).browse(product_tmpl_id)
        return product.categ_id if product else None

    def get_matching_analytic_accounts(self, analytic_model_id: models.Model, plan_id: models.Model):
        return {str(account_id): value
            for analytic_dict in analytic_model_id.mapped('analytic_distribution')
            for account_id, value in analytic_dict.items()
            if self.env[SearchColumns.ANALYTIC.x_model()].sudo().browse(int(account_id)).plan_id == plan_id
            }

    def get_analytic_value(self, val, warehouse_id, facility_id, product_tmpl_id):
        """
        Main method to retrieve the analytic value based on input parameters.
        """
        plan_id = self.get_plan_id_by_warehouse(warehouse_id) or (self.get_plan_id_by_facility(facility_id) if facility_id else False)

        # Validate the 'val' parameter
        if not val or not isinstance(val, str):
            return None

        if val == '--':
            product_category_id = self.get_product_category_id(product_tmpl_id)
            if product_category_id:
                analytic_model_id = self.get_analytic_model(category_id=product_category_id.id, company_id=self.env.company.id)
                if analytic_model_id:
                    if len(analytic_model_id.mapped('analytic_distribution')) == 1:
                        return analytic_model_id.analytic_distribution
                    return self.get_matching_analytic_accounts(analytic_model_id=analytic_model_id, plan_id=plan_id)

            val = val.replace("--", DEFAULT_ANALYTIC)

        # Construct the domain for search
        domain = self.get_domain(
            field_name=SearchColumns.ANALYTIC.x_value(),
            field_value=val
        )

        # Add plan ID filter if the company use facility code to determine prefix
        if plan_id and self.env.company.use_facility_code_to_determine_prefix:
            domain.append(('plan_id', '=', plan_id.id))

        # Search for the analytic account
        account_id = self.search_valid(
            model=SearchColumns.ANALYTIC.x_model(),
            domain=domain
        )

        if account_id:
            return {f"{account_id.id}": 100.0}

        return None


    def get_analytic_model(self, category_id, company_id):
        return self.env['account.analytic.distribution.model'].with_user(SUPERUSER_ID).search([('product_categ_id', '=', category_id),
                                                                                               ('company_id', '=', company_id)])

    def get_facility_id(self, facility_code, company_id):
        return self.env['res.facility'].with_user(SUPERUSER_ID).search([('code', '=ilike', facility_code),
                                                                            ('company_id', '=', company_id)])

    def get_facility_value(self, val):
        if val and not val== '--' and self.env.company.use_facility_code_to_determine_prefix:
            facility_id = self.get_facility_id(facility_code=val, company_id=self.env.company.id)
            return facility_id.id if facility_id else None
        return None

    def _process_data(self, data_dict: dict):
        order_vals = line_vals = {}
        for validate_column in ValidateColumns.names():
            search_id = self.search_column(column=validate_column, data_dict=data_dict)
            if search_id:
                strategy = StrategyFactory.get_strategy(
                    ValidateColumns[validate_column].name
                )
                strategy.process(self.env, search_id, data_dict, order_vals, line_vals)

        for search_column in SearchColumns.names():
            search_id = self.search_column(column=search_column, data_dict=data_dict)
            strategy = StrategyFactory.get_strategy(SearchColumns[search_column].name)
            strategy.process(self.env, search_id, data_dict, order_vals, line_vals)

        # Add the line values prepared by the strategy
        line_vals.update(self._prepare_line_values(data_dict=data_dict, order_vals=order_vals, line_vals=line_vals))
        try:
            # Validate line_vals using the SaleOrderLineData model
            validated_line_vals = SaleOrderLineData.model_validate(line_vals)
            return validated_line_vals.__dict__
        except ValidationError as e:
            # Handle validation error (e.g., log it, raise an exception, etc.)
            print(f"Validation failed: {e}")
            return None

    def _create_orders(self):
        SaleOrderLine = self.env["sale.order.line"].with_user(SUPERUSER_ID)
        for record in self.attachment_ids:
            line_vals_list = []
            data = base64.b64decode(record.datas)
            with tempfile.NamedTemporaryFile(delete=False, suffix=".tmp") as fp:
                fp.write(data)
                fp.seek(0)
                mimetype = record.mimetype or mimetypes.guess_type(record.name)[0]
                if mimetype in EXCEL_MIMETYPES:
                    df = pd.read_excel(fp.name, header=2)  # Using third row as header
                elif mimetype in CSV_MIMETYPES:
                    df = pd.read_csv(fp.name, header=2, keep_default_na=False)  # Using third row as header

                headers = df.columns.tolist()  # Collect headers as list
                df = df.iloc[:-1]  # Exclude last row
                df = df.where(pd.notnull(df), None)
                for _, row in df.iterrows():
                    row_data = row.fillna("").to_dict()  # Convert row to dictionary
                    line_vals_list.append(self._process_data(data_dict=row_data))
            if line_vals_list:
                SaleOrderLine.create(line_vals_list)
                return len(line_vals_list)

    def import_files(self):
        total = 0
        error_lines = []
        for record in self.attachment_ids:
            data = base64.b64decode(record.datas)

            with tempfile.NamedTemporaryFile(delete=False, suffix=".tmp") as fp:
                fp.write(data)
                fp.seek(0)
                mimetype = record.mimetype or mimetypes.guess_type(record.name)[0]
                try:
                    if mimetype in EXCEL_MIMETYPES:
                        self._process_excel(
                            fp.name, record.id, record.name, error_lines
                        )
                    elif mimetype in CSV_MIMETYPES:
                        self._process_csv(fp.name, record.id, record.name, error_lines)
                    else:
                        raise UserError(f"Unsupported file type: {(record.name)}")
                except Exception as e:
                    raise UserError(
                        f"Error while processing the file {record.name}: {str(e)}"
                    )
                finally:
                    fp.close()  # Ensuring the temp file is closed

        if error_lines:
            error_message = "\n".join(
                [
                    f"Line {line_num}: Code '{procedure_code}' not found"
                    for line_num, procedure_code in error_lines
                ]
            )
            raise UserError(f"Errors encountered:\n{error_message}")
        else:
            total = self._create_orders()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Successfully!"),
                'message': _("Total {} record Successfully Imported".format(total,)),
                'type': 'success',
                'sticky': False,
                'next': {
                    'type': 'ir.actions.act_window_close'
                }
            }
        }
