frappe.ui.form.on("Budget", {
    setup(frm) {
        frm.set_query("custom_farm", function () {
            if (!frm.doc.custom_farmer) {
                return {
                    filters: {
                        name: ["=", ""]
                    }
                };
            }

            return {
                filters: {
                    farmer: frm.doc.custom_farmer
                }
            };
        });
    },

    custom_farmer(frm) {
        frm.set_value("custom_farm", "");
    }
});