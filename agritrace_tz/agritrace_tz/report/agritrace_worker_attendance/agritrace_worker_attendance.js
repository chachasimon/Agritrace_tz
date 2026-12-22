frappe.query_reports["AgriTrace Worker Attendance"] = {
    filters: [
        {fieldname: "farmer", label: __("Current Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Current Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "worker", label: __("Farm Worker"), fieldtype: "Link", options: "Farm Worker"},
        {fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1},
        {fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1}
    ]
};
