frappe.ui.form.on("Harvest Record", {
    refresh(frm) {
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