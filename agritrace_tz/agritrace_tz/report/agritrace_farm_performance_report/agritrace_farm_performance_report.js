// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.query_reports["AgriTrace Farm Performance Report"] = {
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
            fieldname: "crop_cycle",
            label: __("Crop Cycle"),
            fieldtype: "Link",
            options: "Crop Cycle"
        },
        {
            fieldname: "agricultural_season",
            label: __("Agricultural Season"),
            fieldtype: "Link",
            options: "Agricultural Season"
        },
        {
            fieldname: "from_date",
            label: __("Planting Date From"),
            fieldtype: "Date"
        },
        {
            fieldname: "to_date",
            label: __("Planting Date To"),
            fieldtype: "Date"
        },
        {
            fieldname: "status",
            label: __("Status"),
            fieldtype: "Select",
            options: "\nPlanned\nPlanted\nGrowing\nHarvesting\nCompleted\nCancelled"
        }
    ]
};