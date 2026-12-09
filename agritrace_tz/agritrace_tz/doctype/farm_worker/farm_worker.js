// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Farm Worker", {
// 	refresh(frm) {

// 	},
// });
// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Farm Worker", {
    refresh(frm) {

        // Show the button only for saved Monthly workers.
        if (!frm.is_new() && frm.doc.payment_type === "Monthly") {

            frm.add_custom_button(
                __("Generate Monthly Salary Invoice"),
                function () {

                    const dialog = new frappe.ui.Dialog({
                        title: __("Generate Monthly Salary Invoice"),

                        fields: [
                            {
                                fieldname: "salary_month",
                                label: __("Salary Month"),
                                fieldtype: "Date",
                                reqd: 1,
                                default: frappe.datetime.get_today().slice(0, 7) + "-01"
                            }
                        ],

                        primary_action_label: __("Generate Draft Invoice"),

                        primary_action(values) {

                            frappe.call({
                                method: "agritrace_tz.agritrace_tz.doctype.farm_worker.farm_worker.generate_monthly_salary_invoice",

                                args: {
                                    worker_name: frm.doc.name,
                                    salary_month: values.salary_month
                                },

                                freeze: true,
                                freeze_message: __("Generating Monthly Salary Invoice..."),

                                callback: function (r) {

                                    if (!r.exc && r.message) {

                                        dialog.hide();

                                        frappe.show_alert({
                                            message: __(
                                                "Draft Purchase Invoice {0} created successfully.",
                                                [r.message.name]
                                            ),
                                            indicator: "green"
                                        });

                                        frappe.set_route(
                                            "Form",
                                            "Purchase Invoice",
                                            r.message.name
                                        );
                                    }
                                }
                            });
                        }
                    });

                    dialog.show();
                },
                __("Actions")
            );
        }
    }
});