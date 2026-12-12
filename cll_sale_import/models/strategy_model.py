from ..dataclasses.datamodels import (Columns, PartnerData, PartnerGroupData,
                                      SaleOrderData, SearchColumns, ValidateColumns)
from .helper_functions import replace_value, handle_nan

WIZARD_MODEL = 'import.sale.order.wizard'

PARTER_NAME_SPLIT = ', -'

class ColumnSearchStrategy:
    def search(self, env, column, data_dict):
        raise NotImplementedError("Subclasses should implement this method.")

class ValidateColumnSearchStrategy(ColumnSearchStrategy):
    def search(self, env, column, data_dict):
        if data_dict.get(ValidateColumns[column].x_name()):
            value = replace_value(handle_nan(data_dict.get(ValidateColumns[column].x_name())))
            if value:
                return env[WIZARD_MODEL].search_valid(
                    model=ValidateColumns[column].x_model(),
                    domain=env[WIZARD_MODEL].get_domain(
                        field_name=ValidateColumns[column].x_value(),
                        field_value=value
                    ),
                    data=data_dict
                )
            return None

class SearchColumnSearchStrategy(ColumnSearchStrategy):
    def search(self,env, column, data_dict):
        if data_dict.get(SearchColumns[column].x_name()):
            value = replace_value(handle_nan(data_dict.get(SearchColumns[column].x_name())))
            if value:
                return env[WIZARD_MODEL].search_valid(
                    model=SearchColumns[column].x_model(),
                    domain=env[WIZARD_MODEL].get_domain(
                        field_name=SearchColumns[column].x_value(),
                        field_value=value
                    )
                )
            return None

class ColumnSearchStrategyFactory:
    @staticmethod
    def get_strategy(column):
        if column in ValidateColumns.names():
            return ValidateColumnSearchStrategy()
        elif column in SearchColumns.names():
            return SearchColumnSearchStrategy()
        else:
            raise ValueError(f"No strategy found for column: {column}")

class ColumnStrategy:
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        pass

class WarehouseStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        order_vals.update({'warehouse_id': search_id.id})

class LotStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        if not isinstance(search_id, bool):
            line_vals.update({'lot_id': search_id.id})

class ProductStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        line_vals.update({'product_id': search_id.id, 'product_template_id': search_id.product_tmpl_id.id, 'product_uom': search_id.uom_id.id})

class ProcedureStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        line_vals.update({'product_id': search_id.id, 'product_template_id': search_id.product_tmpl_id.id, 'product_uom': search_id.uom_id.id})

class PatientStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        if not search_id:
            search_id = env[WIZARD_MODEL].create_data(
                model=SearchColumns.PATIENT.x_model(),
                vals=PartnerData(
                    name=data_dict.get(Columns.PATIENT.value).split(PARTER_NAME_SPLIT)[0],
                    ref=data_dict.get(SearchColumns.PATIENT.x_name()),
                    is_customer=True,
                    partner_group_id=order_vals.get('partner_group_id')
                )
            )
        order_vals.update({'partner_id': search_id.id})

class ProviderStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        provider_name = replace_value(handle_nan(data_dict.get(SearchColumns.PROVIDER.x_name())))
        if search_id:
            line_vals.update({'provider_id': search_id.id})
        elif provider_name and not search_id:
            search_id = env[WIZARD_MODEL].create_data(
                model=SearchColumns.PROVIDER.x_model(),
                vals=PartnerData(
                    name=provider_name,
                    is_provider=True
                )
            )
            line_vals.update({'provider_id': search_id.id})

class ReferStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        refer_name = replace_value(handle_nan(data_dict.get(SearchColumns.REFER.x_name())))
        if search_id:
            line_vals.update({'refer_id': search_id.id})
        if refer_name and not search_id:
            search_id = env[WIZARD_MODEL].create_data(
                model=SearchColumns.REFER.x_model(),
                vals=PartnerData(
                    name=refer_name,
                    is_refer=True
                )
            )
            line_vals.update({'refer_id': search_id.id})

class AnalyticStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        line_vals.update({
            'analytic_distribution': env[WIZARD_MODEL].get_analytic_value(val=data_dict.get(Columns.FACILITY.value),
                                                                          warehouse_id= order_vals.get('warehouse_id'),
                                                                          facility_id= order_vals.get('facility_id'),
                                                                          product_tmpl_id=line_vals.get('product_template_id'))
        })

class FacilityStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        if data_dict.get(Columns.FACILITY_CODE.value):
            order_vals.update({
                'facility_id': env[WIZARD_MODEL].get_facility_value(val=data_dict.get(Columns.FACILITY_CODE.value))
            })

class OrderRefStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        if not search_id:
            order_vals.update(env[WIZARD_MODEL].prepare_order_values(data_dict))
            search_id = env[WIZARD_MODEL].create_data(
                model=SearchColumns.ORDER_REF.x_model(),
                vals=SaleOrderData.model_validate(order_vals)
            )
        elif search_id:
            order_line_ids = search_id.order_line.filtered(lambda l: l.product_id.id == line_vals.get('product_id'))
            for line in order_line_ids:
                line.unlink()
        line_vals.update({'order_id': search_id.id})

class PartnerGroupStrategy(ColumnStrategy):
    def process(self, env, search_id, data_dict, order_vals, line_vals):
        patient_category_name = replace_value(handle_nan(data_dict.get(SearchColumns.PATIENT_CATEGORY.x_name())))
        if search_id:
            order_vals.update({'partner_group_id': search_id.id})
        if patient_category_name and not search_id:
            search_id = env[WIZARD_MODEL].with_context(from_import=True).create_data(
                model=SearchColumns.PATIENT_CATEGORY.x_model(),
                vals=PartnerGroupData(
                    name=patient_category_name
                )
            )
            order_vals.update({'partner_group_id': search_id.id})

class StrategyFactory:
    @staticmethod
    def get_strategy(column_name):
        if column_name == ValidateColumns.WAREHOUSE.name:
            return WarehouseStrategy()
        elif column_name == ValidateColumns.LOT.name:
            return LotStrategy()
        elif column_name == ValidateColumns.PRODUCT.name:
            return ProductStrategy()
        elif column_name == ValidateColumns.PROCEDURE.name:
            return ProcedureStrategy()
        elif column_name == SearchColumns.PATIENT_CATEGORY.name:
            return PartnerGroupStrategy()
        elif column_name == SearchColumns.PATIENT.name:
            return PatientStrategy()
        elif column_name == SearchColumns.PROVIDER.name:
            return ProviderStrategy()
        elif column_name == SearchColumns.REFER.name:
            return ReferStrategy()
        elif column_name == SearchColumns.FACILITY_CODE.name:
            return FacilityStrategy()
        elif column_name == SearchColumns.ANALYTIC.name:
            return AnalyticStrategy()
        elif column_name == SearchColumns.ORDER_REF.name:
            return OrderRefStrategy()
        else:
            return ColumnStrategy()  # Default strategy, does nothing
