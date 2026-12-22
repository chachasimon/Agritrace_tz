frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["AgriTrace Worker Payments"] = {
    method: "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_worker_payments.agritrace_worker_payments.get",
    filters: [
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "worker", label: __("Farm Worker"), fieldtype: "Link", options: "Farm Worker"},
        {fieldname: "currency", label: __("Currency"), fieldtype: "Link", options: "Currency"},
        {fieldname: "from_date", label: __("From Date"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("To Date"), fieldtype: "Date"}
    ]
};
