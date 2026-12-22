frappe.query_reports["AgriTrace Farm Inventory Valuation"] = {
    filters: [
        {
            fieldname: "company",
            label: __("Company"),
            fieldtype: "Link",
            options: "Company",
            default: frappe.defaults.get_user_default("Company"),
            reqd: 1
        },
        {
            fieldname: "to_date",
            label: __("Balance As Of"),
            fieldtype: "Date",
            default: frappe.datetime.get_today(),
            reqd: 1
        },
        {
            fieldname: "farmer",
            label: __("Farmer"),
            fieldtype: "Link",
            options: "Farmer"
        },
        {
            fieldname: "farm",
            label: __("Farm"),
            fieldtype: "Link",
            options: "Farm"
        },
        {
            fieldname: "classification",
            label: __("Current Item Group Classification"),
            fieldtype: "Select",
            options: "\nAgricultural Input\nHarvested Produce\nOther\nUnclassified\nClassification unavailable"
        }
    ]
};
