import frappe


def execute():
    frappe.db.delete(
        "Property Setter",
        {
            "doc_type": "Harvest Record",
            "doctype_or_field": "DocType",
            "property": "autoname",
        },
    )
