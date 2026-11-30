from enum import IntEnum

from typing import Optional
from .enum_ext import EnumExt

from datetime import datetime

from pydantic import BaseModel

class InvoiceStatus(EnumExt):
    DRAFT = ('draft', 'Draft')
    PAID = ('paid', 'Paid')
    UNPAID = ('unpaid', 'Unpaid')
    PARTIALLY = ('partially_paid', 'Partially Paid')
    CANCELLED = ('cancelled', 'Cancelled')
    OPEN = ('open', 'Open')
    CLOSED = ('closed', 'Closed')

class VisitType(EnumExt):
    NEW =("new", "1.New Patient Visit")
    FOLLOW =("follow", "2.Follow-up Visit")
    CHECK =("check", "3.Check-up Visit")
    VACCINATE =("vaccination", "4.For Vaccination Service")
    MEDICAL =("medical", "5.Home Medical Care")
    ATTENDANT =("attendant", "6.Attendant Consult")

class PartOfPackage(EnumExt):
    YES = ('yes', 'Yes')
    NO = ('no', 'No')

class PartnerData(BaseModel):
    name : str
    ref : Optional[str] = ''
    is_customer : Optional[bool] = False
    is_provider : Optional[bool] = False
    is_refer : Optional[bool] = False
    partner_group_id : Optional[int] = False

class PartnerGroupData(BaseModel):
    name : str

class SaleOrderData(BaseModel):
    name : str
    partner_id : int
    date_order : Optional[datetime] = None
    warehouse_id : int
    refer_specific : Optional[str] = ''
    ehr_invoice_status : Optional[str] = ''
    visit_type : Optional[str] = ''
    facility_id : Optional[int] = False
    partner_group_id : Optional[int] = False

class SaleOrderLineData(BaseModel):
    order_id : int
    product_id : int
    # product_template_id : int
    name : str
    price_unit : Optional[float] = 0.0
    ehr_discount : Optional[float] = 0.0
    product_uom_qty : Optional[float] = 0.0
    tax_ids : Optional[list] = []
    provider_id : Optional[int] = False
    refer_id : Optional[int] = False
    analytic_distribution : Optional[dict] = {}
    discount : Optional[float] = 0.00
    lot_id : Optional[int] = False
    expired_date : Optional[datetime] = False
    is_product_part : Optional[str] = False
    warehouse_id : Optional[int] = False

class ColumnIndex(IntEnum):
    COL = 0
    FIELD = 1
    MODEL = 2

class ValidateColumns(EnumExt):
    PRODUCT = ('Product ID', 'default_code', 'product.product')
    WAREHOUSE = ('Facility Name', 'name', 'stock.warehouse')
    LOT = ('Batch No', 'name', 'stock.lot')
    PROCEDURE = ('Procedure Code', 'default_code', 'product.product')
    FACILITY_CODE = ('Facility Code', 'code', 'res.facility')

class SearchColumns(EnumExt):
    PATIENT_CATEGORY = ('Patient Category', 'name', 'res.partner.group')
    PATIENT = ('Patient Record ID', 'ref', 'res.partner')
    PROVIDER = ('Provider Name', 'name', 'res.partner')
    REFER = ('Referred By', 'name', 'res.partner')
    FACILITY_CODE = ('Facility Code', 'code', 'res.facility')
    ANALYTIC = ('Facility Resource', 'name', 'account.analytic.account')
    ORDER_REF = ('Invoice #', 'name', 'sale.order')

class Columns(EnumExt):
    DATE = 'Invoice Date'
    DISPENSED_DATE = 'Invoice (Dispensed) Date'
    REFER_SPECIFIC = 'Referral Specific Source'
    INVOICE_STATUS = 'Invoice Status'
    VISIT = 'Visit Type'
    PRODUCT_DESCRIPTION = 'Product Name'
    PROCEDURE_DESCRIPTION = 'Procedure Code Description'
    PRICE_UNIT = 'Charge'
    PRORATE_CHARGE = 'Prorate Charge'
    RETAIL_PRICE = 'Retail Price / Item'
    QUANTITY = 'Quantity'
    DISPENSED_QTY = 'Dispensed Qty'
    DISCOUNT = 'Discount Amount'
    TAX = 'Tax Amount'
    PROVIDER = 'Provider Name'
    PATIENT = 'Patient Name'
    EXPIRY_DATE = 'Expiry Date'
    IS_PART = 'Is Product Part of Package'
    FACILITY = 'Facility Resource'
    TOTAL = 'Total Charge'
    FACILITY_CODE = 'Facility Code'
