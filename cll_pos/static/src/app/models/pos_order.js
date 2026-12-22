/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { PosStore } from "@point_of_sale/app/services/pos_store";

patch(PosOrder.prototype, {
    initState() {
        super.initState(...arguments);
        this.uiState.isSentOnce = false;
    },
});

patch(PosStore.prototype, {
    async sendOrderInPreparation(order, opts = {}) {
        const isReprint = Boolean(order.uiState.isSentOnce);
        const isPrinted = await super.sendOrderInPreparation(order, {
            ...opts,
            isReprint,
        });

        if (isPrinted) {
            order.uiState.isSentOnce = true;
        }
        return isPrinted;
    },
});