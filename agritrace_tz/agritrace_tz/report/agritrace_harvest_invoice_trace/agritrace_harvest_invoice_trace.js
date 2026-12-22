frappe.query_reports["AgriTrace Harvest Invoice Trace"] = {
    filters: [
        {fieldname: "farmer", label: __("Farmer"), fieldtype: "Link", options: "Farmer"},
        {fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Farm"},
        {fieldname: "crop", label: __("Crop"), fieldtype: "Link", options: "Crop"},
        {fieldname: "crop_cycle", label: __("Crop Cycle"), fieldtype: "Link", options: "Crop Cycle"},
        {
            fieldname: "agricultural_season",
            label: __("Agricultural Season"),
            fieldtype: "Link",
            options: "Agricultural Season"
        },
        {fieldname: "from_date", label: __("Harvest Date From"), fieldtype: "Date"},
        {fieldname: "to_date", label: __("Harvest Date To"), fieldtype: "Date"}
    ]
};
