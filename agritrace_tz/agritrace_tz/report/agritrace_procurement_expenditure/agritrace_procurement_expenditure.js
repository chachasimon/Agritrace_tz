frappe.query_reports["AgriTrace Procurement Expenditure"] = {
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company"), reqd: 1},
        {fieldname: "from_date", label: __("Document Date From"), fieldtype: "Date", default: frappe.datetime.year_start(), reqd: 1},
        {fieldname: "to_date", label: __("Document Date To / Balance Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1},
        {fieldname: "supplier", label: __("Supplier"), fieldtype: "Link", options: "Supplier"},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "item", label: __("Item"), fieldtype: "Link", options: "Item"},
        {fieldname: "item_group", label: __("Item Group (Exact)"), fieldtype: "Link", options: "Item Group"},
        {fieldname: "status", label: __("Document Status"), fieldtype: "Data"}
    ]
};
