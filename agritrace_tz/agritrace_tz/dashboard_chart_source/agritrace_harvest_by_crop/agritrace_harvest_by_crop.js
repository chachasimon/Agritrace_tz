frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["AgriTrace Harvest by Crop"] = {
    method: "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop.get",
    filters: [
        {
            fieldname: "farmer",
            label: __("Farmer"),
            fieldtype: "Link",
            options: "Farmer"
        },
        {
            fieldname: "farm",
            label: __("Farm"),
            fieldtype: "Link",
            options: "Farm"
        },
        {
            fieldname: "crop",
            label: __("Crop"),
            fieldtype: "Link",
            options: "Crop"
        },
        {
            fieldname: "agricultural_season",
            label: __("Agricultural Season"),
            fieldtype: "Link",
            options: "Agricultural Season"
        },
        {
            fieldname: "from_date",
            label: __("Harvest Date From"),
            fieldtype: "Date"
        },
        {
            fieldname: "to_date",
            label: __("Harvest Date To"),
            fieldtype: "Date"
        }
    ]
};
