frappe.query_reports["AgriTrace Worker Payroll Detail"] = {
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company"},
        {fieldname: "farmer", label: __("Current Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Current Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "worker", label: __("Farm Worker"), fieldtype: "Link", options: "Farm Worker"},
        {fieldname: "payment_type", label: __("Payroll Frequency"), fieldtype: "Select", options: "\nDaily\nWeekly\nMonthly"},
        {fieldname: "from_date", label: __("Period From"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("Period To"), fieldtype: "Date"}
    ]
};
