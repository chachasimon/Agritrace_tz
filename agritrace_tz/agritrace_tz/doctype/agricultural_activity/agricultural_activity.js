// Copyright (c) 2026, aakvatech limited and contributors
// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Agricultural Activity", {

    refresh(frm) {

        // Only show the button for saved Draft Activities
        // that do not already have a Stock Entry.
        if (
            !frm.is_new() &&
            frm.doc.docstatus === 0 &&
            !frm.doc.custom_stock_entry
        ) {

            frm.add_custom_button(
                __("Create Stock Entry"),
                function () {

                    // Ensure Activity Input rows exist
                    if (!frm.doc.activity_input || !frm.doc.activity_input.length) {
                        frappe.msgprint(
                            __("Please add at least one Activity Input before creating Stock Entry.")
                        );
                        return;
                    }

                    // Ask for confirmation
                    frappe.confirm(
                        __(
                            "Create a Draft Material Issue Stock Entry for the inputs used in this Agricultural Activity?"
                        ),

                        function () {

                            // Call the Python controller method
                            frm.call({
                                doc: frm.doc,
                                method: "create_stock_entry",
                                freeze: true,
                                freeze_message: __("Creating Stock Entry...")

                            }).then(r => {

                                if (r.message) {

                                    frappe.show_alert({
                                        message: __(
                                            "Stock Entry {0} created successfully.",
                                            [r.message.stock_entry]
                                        ),
                                        indicator: "green"
                                    });

                                    // Reload form to display the linked Stock Entry
                                    frm.reload_doc();
                                }

                            });
                        }
                    );

                }
            );
        }

        // Display a link to an already-created Stock Entry
        if (frm.doc.custom_stock_entry) {

            frm.add_custom_button(
                __("View Stock Entry"),
                function () {

                    frappe.set_route(
                        "Form",
                        "Stock Entry",
                        frm.doc.custom_stock_entry
                    );

                }
            );
        }
    }
});