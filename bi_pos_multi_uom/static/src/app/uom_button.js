/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { usePos } from "@point_of_sale/app/hooks/pos_hook";
import { MultiUOMPopup } from "./uom_popup";
import { patch } from "@web/core/utils/patch";

patch(ControlButtons.prototype, {

    setup() {
        super.setup(...arguments);
        this.pos = usePos();
        this.dialog = useService("dialog");
        this.orm = useService("orm");
    },
    get filter_uom() {
        var list = [];
        var currentOrder = this.pos.getOrder();
        var selected_line = currentOrder.getSelectedOrderline().product_id;
        var selected_orderline = currentOrder.getSelectedOrderline();

        if (this.env.services.pos.point_of_sale_uom) {
            for (var uom_id of this.env.services.pos.point_of_sale_uom) {
                if (selected_line.raw.id == uom_id?.product_uom_line_id?.raw?.id) {
                    if (uom_id?.unit_of_measure_id?.raw?.id) {
                        list.push({
                            id: uom_id.unit_of_measure_id.raw.id,
                            label: uom_id.unit_of_measure_id.raw.name,
                            sale_price: uom_id.sale_price,
                            symbol: this.env.services.pos.currency.symbol,
                            selected_orderline: selected_orderline,
                        });
                    }
                }
            }
        }
        return list;
    },


    async onClickUom() {
        if(this.pos.getOrder().getSelectedOrderline()){
            if(this.pos.getOrder().getSelectedOrderline().product_id.point_of_sale_uom){
                if(this.pos.getOrder().getSelectedOrderline().product_id.raw.product_uom_ids.length > 0){
                    if(this.pos.getOrder().getSelectedOrderline().product_id.raw.product_uom_ids[0]){
                        const { confirmed } = await this.dialog.add(MultiUOMPopup, {
                            title: _t("Product Multi UOM"),
                            list: this.filter_uom,
                        });
                    }else{
                        alert('There Is UOM not defined.');
                    }
                } else {
                    alert('There Is No Another UOM In This Product.');
                }
            } else {
                alert('There Is No UOM');
            }
        } else {
            alert('Add Product First.');
        }
    }

})