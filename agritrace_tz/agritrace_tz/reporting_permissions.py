import frappe
from frappe import _


def restrict_manager_farm(filters):
    user = frappe.session.user
    roles = frappe.get_roles(user)
    if user == "Administrator" or "System Manager" in roles or "AgriTrace Manager" not in roles:
        return
    permissions = frappe.get_all(
        "User Permission",
        filters={"user": user, "allow": "Farm", "apply_to_all_doctypes": 1},
        pluck="for_value",
        limit_page_length=0,
    )
    farms = {farm for farm in permissions if farm}
    if not farms:
        frappe.throw(
            _("An administrator must assign an explicit Farm User Permission for reporting."),
            frappe.PermissionError,
        )
    selected = filters.get("farm")
    if selected and selected not in farms:
        frappe.throw(_("You cannot access the selected Farm."), frappe.PermissionError)
    if not selected:
        if len(farms) != 1:
            frappe.throw(_("Select one of your authorized Farms."), frappe.PermissionError)
        filters["farm"] = next(iter(farms))
