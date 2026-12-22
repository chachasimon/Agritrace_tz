frappe.ui.form.on("Farm Budget Account Mapping", {
    setup(frm) {
        frm.set_query("account", () => ({
            filters: {company: frm.doc.company, root_type: frm.doc.budget_type, is_group: 0}
        }));
        frm.set_query("farm_budget", () => ({
            filters: {farm: frm.doc.farm, company: frm.doc.company}
        }));
    }
});
