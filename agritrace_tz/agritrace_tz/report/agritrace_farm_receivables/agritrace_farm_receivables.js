frappe.query_reports["AgriTrace Farm Receivables"] = {
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company"), reqd: 1},
        {fieldname: "to_date", label: __("Report Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1},
        {fieldname: "from_date", label: __("Invoice Date From"), fieldtype: "Date"},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "party", label: __("Customer"), fieldtype: "Link", options: "Customer"}
    ]
};
