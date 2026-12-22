/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { PosTicketPrinterPlugin } from "@point_of_sale/app/plugins/pos_ticket_printer_plugin";

export const removeDecimals = (value) =>
    value ? String(value).replace(/(\d)\.\d+/, "$1") : value;

export const amountOnly = (value) => {
    const match = value ? String(value).match(/\d[\d,]*/) : null;
    if (!match) {
        return value;
    }
    const sign = String(value).includes("-") ? "-" : "";
    return sign + match[0];
};

/** Apply a formatter to selected fields of an object. */
export const formatFields = (target, fields, formatter) => {
    if (!target) {
        return;
    }
    for (const field of fields) {
        target[field] = formatter(target[field]);
    }
};

patch(PosTicketPrinterPlugin.prototype, {
    getOrderReceiptData(order, opts) {
        const receiptData = super.getOrderReceiptData(...arguments);
        receiptData.extra_data.isSentOnce = Boolean(order?.uiState?.isSentOnce);
        this._formatReceiptAmounts(receiptData);
        console.log("receiptData", receiptData);
        return receiptData;
    },

    _formatReceiptAmounts({ lines = [], payments = [], extra_data }) {
        // Lines: number only
        for (const line of lines) {
            formatFields(line, ["unit_price", "price_subtotal_incl"], amountOnly);
        }
        // Total and payments: keep currency
        formatFields(extra_data.prices, ["total_amount"], removeDecimals);
        for (const payment of payments) {
            formatFields(payment, ["amount"], removeDecimals);
        }
    },
});