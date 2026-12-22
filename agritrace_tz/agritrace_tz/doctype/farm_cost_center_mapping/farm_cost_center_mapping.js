frappe.ui.form.on("Farm Cost Center Mapping", {
    setup(frm) {
        frm.set_query("cost_center", () => ({
            filters: {company: frm.doc.company, is_group: 0}
        }));
        frm.set_query("crop_cycle", () => ({
            filters: {farm: frm.doc.farm}
        }));
    }
});
