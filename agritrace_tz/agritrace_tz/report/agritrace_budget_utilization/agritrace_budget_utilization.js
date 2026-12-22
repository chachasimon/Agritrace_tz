frappe.query_reports["AgriTrace Budget Utilization"] = {
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company"), reqd: 1},
        {fieldname: "from_date", label: __("Budget Overlap From"), fieldtype: "Date", default: frappe.datetime.year_start(), reqd: 1},
        {fieldname: "to_date", label: __("Budget Overlap To"), fieldtype: "Date", default: frappe.datetime.year_end(), reqd: 1},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"}
    ]
};
