function sync_harvest_detail_uom(frm) {
    (frm.doc.harvest_detail || []).forEach((row) => {
        row.uom = frm.doc.uom;
    });
    frm.refresh_field("harvest_detail");
}

frappe.ui.form.on("Harvest Record", {
    uom(frm) {
        sync_harvest_detail_uom(frm);
    },

    harvest_detail_add(frm, cdt, cdn) {
        frappe.model.set_value(cdt, cdn, "uom", frm.doc.uom);
        frm.refresh_field("harvest_detail");
    },

    refresh(frm) {
        sync_harvest_detail_uom(frm);

        if (
            frm.doc.docstatus === 0 &&
            !frm.is_new() &&
            !frm.doc.stock_entry
        ) {
            frm.add_custom_button(__("Create Stock Entry"), function () {
                if (!frm.doc.custom_produce_warehouse) {
                    frappe.msgprint(
                        __("Please select a Produce Warehouse first.")
                    );
                    return;
                }

                frappe.confirm(
                    __("Create a Draft Stock Entry for the accepted harvest quantity? Rejected produce will be excluded."),
                    function () {
                        frm.call("create_stock_entry").then((r) => {
                            if (r.message) {
                                frappe.show_alert({
                                    message: __(
                                        "Draft Stock Entry {0} created successfully.",
                                        [r.message.stock_entry]
                                    ),
                                    indicator: "green"
                                });

                                frm.reload_doc();
                            }
                        });
                    }
                );
            }).addClass("btn-primary");
        }
    }
});