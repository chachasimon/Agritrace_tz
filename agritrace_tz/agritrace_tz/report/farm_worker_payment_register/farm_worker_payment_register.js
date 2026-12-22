// Copyright (c) 2026, aakvatech limited and contributors
// For license information, please see license.txt

frappe.query_reports["Farm Worker Payment Register"] = {
    formatter(value, row, column, data, default_formatter) {
        if (column.fieldtype === "Currency" && data && !data.currency) {
            return value == null ? "" : frappe.format(value, {fieldtype: "Float"});
        }
        return default_formatter(value, row, column, data);
    },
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
            fieldname: "worker",
            label: __("Farm Worker"),
            fieldtype: "Link",
            options: "Farm Worker"
        },
        {
            fieldname: "payment_type",
            label: __("Payment Type"),
            fieldtype: "Select",
            options: "\nPer Task\nDaily\nWeekly\nMonthly"
        },
        {
            fieldname: "from_date",
            label: __("From Date"),
            fieldtype: "Date"
        },
        {
            fieldname: "to_date",
            label: __("To Date"),
            fieldtype: "Date"
        },
        {
            fieldname: "status",
            label: __("Settlement Status"),
            fieldtype: "Select",
            options: "\nPaid\nPartially Paid\nUnpaid\nDraft Invoice\nWithheld\nPayment allocation unknown\nCurrency unverified\nPossible duplicate - excluded from totals"
        }
    ]
};
