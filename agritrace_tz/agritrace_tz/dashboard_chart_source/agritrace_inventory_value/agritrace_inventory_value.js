frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["AgriTrace Inventory Value"] = {
    method: "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_inventory_value.agritrace_inventory_value.get",
    filters: [
        {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company"},
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "classification", label: __("Current Item Group Classification"), fieldtype: "Select", options: "\nAgricultural Input\nHarvested Produce\nOther\nUnclassified\nClassification unavailable"},
        {fieldname: "to_date", label: __("Balance As Of"), fieldtype: "Date"}
    ]
};
