frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["AgriTrace Input Issuance Trends"] = {
    method: "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_input_issuance_trends.agritrace_input_issuance_trends.get",
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company"},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "from_date", label: __("Stock Posting From"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("Stock Posting To"), fieldtype: "Date"}
    ]
};
