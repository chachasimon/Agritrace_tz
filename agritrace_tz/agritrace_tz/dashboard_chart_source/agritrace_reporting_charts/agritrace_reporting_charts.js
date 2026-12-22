frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["AgriTrace Reporting Charts"] = {
    method: "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_reporting_charts.agritrace_reporting_charts.get",
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company"},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "crop", label: __("Crop (yield charts)"), fieldtype: "Link", options: "Crop"},
        {fieldname: "currency", label: __("Payroll Currency"), fieldtype: "Link", options: "Currency"},
        {fieldname: "yield_unit", label: __("Yield Unit (e.g. Kg / Acre)"), fieldtype: "Data"},
        {fieldname: "from_date", label: __("From Date"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("To Date"), fieldtype: "Date"}
    ]
};
