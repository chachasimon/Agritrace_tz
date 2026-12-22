frappe.query_reports["AgriTrace Low Stock"] = {
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company"), reqd: 1},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "classification", label: __("Current Classification"), fieldtype: "Select", options: "\nAgricultural Input\nHarvested Produce\nOther\nUnclassified\nClassification unavailable"}
    ]
};
