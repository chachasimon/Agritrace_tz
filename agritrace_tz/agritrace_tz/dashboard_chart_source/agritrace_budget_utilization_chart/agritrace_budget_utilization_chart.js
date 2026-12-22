frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["AgriTrace Budget Utilization Chart"] = {
    method: "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_budget_utilization_chart.agritrace_budget_utilization_chart.get",
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company"},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "from_date", label: __("Budget Overlap From"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("Budget Overlap To"), fieldtype: "Date"}
    ]
};
