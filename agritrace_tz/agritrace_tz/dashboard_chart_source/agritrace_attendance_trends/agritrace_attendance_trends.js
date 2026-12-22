frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["AgriTrace Attendance Trends"] = {
    method: "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_attendance_trends.agritrace_attendance_trends.get",
    filters: [
        {fieldname: "farmer", label: __("Current Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Current Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "worker", label: __("Farm Worker"), fieldtype: "Link", options: "Farm Worker"},
        {fieldname: "from_date", label: __("From Date"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("To Date"), fieldtype: "Date"}
    ]
};
