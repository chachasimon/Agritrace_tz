frappe.query_reports["AgriTrace Worker Costs by Farm"] = {
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1, default: frappe.defaults.get_user_default("Company")},
        {fieldname: "from_date", label: __("Posting Date From"), fieldtype: "Date", reqd: 1, default: frappe.datetime.year_start()},
        {fieldname: "to_date", label: __("Posting Date To"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today()},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"}
    ]
};
