import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class FarmCostCenterMapping(Document):
    def validate(self):
        validate_mapping(self)


def validate_mapping(doc):
    if not doc.company or not doc.cost_center or not doc.farm or not doc.valid_from:
        frappe.throw(_("Company, Cost Center, Farm and Valid From are required."))
    if doc.valid_to and getdate(doc.valid_to) < getdate(doc.valid_from):
        frappe.throw(_("Valid To cannot be before Valid From."))
    for doctype, name in (
        ("Company", doc.company),
        ("Cost Center", doc.cost_center),
        ("Farm", doc.farm),
    ):
        if not frappe.has_permission(doctype, "read", name):
            frappe.throw(_("You cannot access the selected {0}.").format(doctype), frappe.PermissionError)

    center = frappe.db.get_value(
        "Cost Center", doc.cost_center, ["company", "is_group"], as_dict=True
    )
    if not center or center.company != doc.company or center.is_group:
        frappe.throw(_("Select a non-group Cost Center belonging to the selected Company."))
    farmer = frappe.db.get_value("Farm", doc.farm, "farmer")
    if not farmer:
        frappe.throw(_("The selected Farm must have a Farmer."))
    if doc.get("crop_cycle"):
        if not frappe.has_permission("Crop Cycle", "read", doc.crop_cycle):
            frappe.throw(_("You cannot access the selected Crop Cycle."), frappe.PermissionError)
        cycle = frappe.db.get_value("Crop Cycle", doc.crop_cycle, ["farm", "farmer"], as_dict=True)
        if not cycle or cycle.farm != doc.farm or cycle.farmer != farmer:
            frappe.throw(_("The selected Crop Cycle must belong to the mapped Farm and Farmer."))

    if doc.docstatus == 1:
        locked = frappe.db.sql(
            "SELECT name FROM `tabCost Center` WHERE name = %s FOR UPDATE",
            doc.cost_center,
        )
        if not locked:
            frappe.throw(_("The selected Cost Center no longer exists."))
        overlaps = frappe.db.sql(
            """
            SELECT name FROM `tabFarm Cost Center Mapping`
            WHERE cost_center = %(cost_center)s
                AND docstatus = 1
                AND name != %(name)s
                AND (valid_to IS NULL OR valid_to >= %(valid_from)s)
                AND (%(valid_to)s IS NULL OR valid_from <= %(valid_to)s)
            LIMIT 1 FOR UPDATE
            """,
            {
                "cost_center": doc.cost_center,
                "name": doc.name or "",
                "valid_from": doc.valid_from,
                "valid_to": doc.valid_to or None,
            },
        )
        if overlaps:
            frappe.throw(_("A submitted mapping already covers part of this Cost Center's date range."))
