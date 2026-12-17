import json

import frappe


def execute():
    frappe.db.delete(
        "Property Setter",
        {
            "doc_type": "Harvest Record",
            "doctype_or_field": "DocField",
            "field_name": "harvest_reference",
        },
    )

    field_order_setters = frappe.get_all(
        "Property Setter",
        filters={
            "doc_type": "Harvest Record",
            "doctype_or_field": "DocType",
            "property": "field_order",
        },
        pluck="name",
    )
    for setter_name in field_order_setters:
        field_order = frappe.db.get_value(
            "Property Setter", setter_name, "value"
        )
        if not field_order:
            continue

        fields = json.loads(field_order)
        if "harvest_reference" in fields:
            fields.remove("harvest_reference")
            frappe.db.set_value(
                "Property Setter",
                setter_name,
                "value",
                json.dumps(fields),
                update_modified=False,
            )
