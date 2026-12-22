frappe.query_reports["AgriTrace Input Consumption"] = {
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company"), reqd: 1},
        {fieldname: "from_date", label: __("Stock Posting From"), fieldtype: "Date", default: frappe.datetime.year_start(), reqd: 1},
        {fieldname: "to_date", label: __("Stock Posting To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"}
    ]
};
