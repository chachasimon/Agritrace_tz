// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Farm Income", {
// 	refresh(frm) {

// 	},
// });
frappe.ui.form.on("Farm Income", {
    setup(frm) {
        frm.set_query("custom_accounting_document", function () {
            if (!frm.doc.farmer || !frm.doc.farm) {
                return {
                    filters: {
                        name: ["=", ""]
                    }
                };
            }

            return {
                filters: {
                    custom_farmer: frm.doc.farmer,
                    custom_farm: frm.doc.farm,
                    docstatus: 1,
                    is_return: 0
                }
            };
        });
    },

    farmer(frm) {
        frm.set_value("custom_accounting_document", "");
    },

    farm(frm) {
        frm.set_value("custom_accounting_document", "");
    }
});
