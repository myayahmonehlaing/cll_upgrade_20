import { patch } from "@web/core/utils/patch";
import { Orderline } from "@point_of_sale/app/components/orderline/orderline";
import { formatCurrency } from "@web/core/currency";


patch(Orderline.prototype, {
    get customUomPriceStr() {
        const line = this.line;
        const price = formatCurrency(line.currencyDisplayPriceUnit ?? 0, line.currency.id);
        const uom =
            line.custom_uom_id
                ? line.custom_uom_id
                : line.product_id?.uom_id?.name || "";
        return `${price} / ${uom}`;
    },
});
