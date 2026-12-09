frappe.ui.form.on("Farm Expense", {
    setup(frm) {
        // Filter accounting documents by selected farmer and farm
        frm.set_query("custom_accounting_document", function () {
            if (!frm.doc.custom_accounting_document_type) {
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
                    docstatus: 1
                }
            };
        });
    },

    crop_cycle(frm) {
        // Clear accounting document when Crop Cycle changes
        frm.set_value("custom_accounting_document", "");
        
        // Clear dependent fields when Crop Cycle is removed
        if (!frm.doc.crop_cycle) {
            frm.set_value("farmer", "");
            frm.set_value("farm", "");
        }
    },

    custom_accounting_document_type(frm) {
        frm.set_value("custom_accounting_document", "");
    }
});