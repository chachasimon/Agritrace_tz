frappe.query_reports["AgriTrace Worker Payment Summary"] = {
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company"},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "worker", label: __("Farm Worker"), fieldtype: "Link", options: "Farm Worker"},
        {fieldname: "payment_type", label: __("Payroll Frequency"), fieldtype: "Select", options: "\nDaily\nWeekly\nMonthly"},
        {fieldname: "from_date", label: __("From Date"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("To Date"), fieldtype: "Date"},
        {fieldname: "outstanding_only", label: __("Outstanding or Unknown Only"), fieldtype: "Check"}
    ]
};
