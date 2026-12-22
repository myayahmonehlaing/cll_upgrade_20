/** @odoo-module */

import {Component, signal, t, useProps, xml} from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { useRef, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/hooks/pos_hook";
import { useService } from "@web/core/utils/hooks";


// IMPROVEMENT: This code is very similar to TextInputPopup.
//      Combining them would reduce the code.
// export class MultiUOMPopup extends AbstractAwaitablePopup {
export class MultiUOMPopup extends Component {
    static template = "bi_pos_multi_uom.MultiUOMPopup";
    static components = { Dialog };
    inputRef = signal.ref();

    props = useProps({
        close: t.function(),
        list:  t.array(),
        title: t.string(),
    });

    setup() {
        super.setup();
        this.pos=usePos();
        this.dialogService = useService("dialog");
    }

    selectItem(itemId,item_sale_price, item_label, selected_orderline) {
        if (this.pos.getOrder().getOrderlines().length > 1){
            for(var line of this.pos.getOrder().getOrderlines()){
                if(line.product_id.id == selected_orderline.product_id.id){
                    if(line.custom_uom_id == itemId && line.price_unit == item_sale_price){
                        if(line.price_manually_set === true){
                            var final_qty = line.qty + selected_orderline.qty;
                            line.set_quantity(final_qty);
                            this.pos.get_order().remove_orderline(selected_orderline);
                        }
                        this.props.close();
                    }
                }
            }
        }
        selected_orderline.price_type = "manual";
        selected_orderline.setUnitPrice(item_sale_price);
        selected_orderline.set_custom_uom_id(item_label);
        selected_orderline.set_custom_uom_number_id(itemId);
        this.props.close();
    }

    close() {
        this.props.close();
    };
    
    
}
