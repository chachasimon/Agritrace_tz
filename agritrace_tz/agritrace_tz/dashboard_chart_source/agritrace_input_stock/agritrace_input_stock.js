frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["AgriTrace Input Stock"] = {
    method: "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_input_stock.agritrace_input_stock.get",
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company"},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "to_date", label: __("Balance As Of"), fieldtype: "Date"}
    ]
};
