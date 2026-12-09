frappe.ui.form.on("Produce quality Inspection", {

    setup(frm) {
        frm.set_query("harvest_record", function () {
            let filters = {};

            if (frm.doc.farmer) {
                filters.farmer = frm.doc.farmer;
            }

            return {
                filters: filters
            };
        });
    },

    farmer(frm) {
        frm.set_value("harvest_record", "");
    },

    harvest_record(frm) {
        if (!frm.doc.harvest_record) {
            return;
        }

        frappe.db.get_doc(
            "Harvest Record",
            frm.doc.harvest_record
        ).then(harvest => {

            if (
                frm.doc.farmer &&
                harvest.farmer !== frm.doc.farmer
            ) {
                frappe.msgprint(
                    __("The selected Harvest Record belongs to another Farmer.")
                );

                frm.set_value("harvest_record", "");
                return;
            }

            frm.set_value("farmer", harvest.farmer);
        });
    },

    quality_inspection(frm) {
        if (!frm.doc.quality_inspection) {
            return;
        }

        frappe.db.get_doc(
            "Quality Inspection",
            frm.doc.quality_inspection
        ).then(inspection => {

            if (inspection.inspected_by) {
                frm.set_value(
                    "inspector",
                    inspection.inspected_by
                );
            }

            if (
                inspection.report_date &&
                !frm.doc.inspection_date
            ) {
                frm.set_value(
                    "inspection_date",
                    inspection.report_date
                );
            }

            let status = "Requires Review";

            if (inspection.status === "Accepted") {
                status = "Accepted";
            } else if (inspection.status === "Rejected") {
                status = "Rejected";
            }

            frm.set_value("qualitry_status", status);
        });
    }

});