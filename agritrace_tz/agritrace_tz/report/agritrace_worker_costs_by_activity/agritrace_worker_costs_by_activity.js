frappe.query_reports["AgriTrace Worker Costs by Activity"] = {
    filters: [
        {fieldname: "from_date", label: __("Activity Date From"), fieldtype: "Date", reqd: 1, default: frappe.datetime.year_start()},
        {fieldname: "to_date", label: __("Activity Date To"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today()},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "worker", label: __("Worker"), fieldtype: "Link", options: "Farm Worker"},
        {fieldname: "activity_type", label: __("Activity Type"), fieldtype: "Link", options: "Farm Activity Type"}
    ]
};
