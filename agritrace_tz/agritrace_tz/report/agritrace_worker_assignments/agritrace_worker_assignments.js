frappe.query_reports["AgriTrace Worker Assignments"] = {
    filters: [
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "worker", label: __("Farm Worker"), fieldtype: "Link", options: "Farm Worker"},
        {fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nActive\nCompleted\nCancelled"},
        {fieldname: "from_date", label: __("Start Date From"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("Start Date To"), fieldtype: "Date"}
    ]
};
