import frappe
from frappe import _
from frappe.utils import getdate

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view worker assignments."))
    restrict_manager_farm(filters)
    if not frappe.has_permission("Farm Worker Assignment", "report"):
        frappe.throw(_("Farm Worker Assignment report permission is required."), frappe.PermissionError)
    if filters.get("from_date") and filters.get("to_date"):
        if getdate(filters.from_date) > getdate(filters.to_date):
            frappe.throw(_("Start Date From cannot be after Start Date To."))

    conditions = []
    for field in ("farmer", "farm", "worker", "status"):
        if filters.get(field):
            conditions.append([field, "=", filters[field]])
    if filters.get("from_date"):
        conditions.append(["start_date", ">=", filters.from_date])
    if filters.get("to_date"):
        conditions.append(["start_date", "<=", filters.to_date])

    rows = frappe.get_list(
        "Farm Worker Assignment",
        filters=conditions,
        fields=["name", "farmer", "farm", "worker", "crop_cycle", "plot",
                "start_date", "end_date", "assigned_roles", "status"],
        order_by="start_date desc, name asc",
        limit_page_length=0,
    )
    columns = [
        {"label": _("Assignment"), "fieldname": "name", "fieldtype": "Link", "options": "Farm Worker Assignment", "width": 150},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Worker"), "fieldname": "worker", "fieldtype": "Link", "options": "Farm Worker", "width": 140},
        {"label": _("Crop Cycle"), "fieldname": "crop_cycle", "fieldtype": "Link", "options": "Crop Cycle", "width": 140},
        {"label": _("Plot"), "fieldname": "plot", "fieldtype": "Link", "options": "Farm Plot", "width": 140},
        {"label": _("Start Date"), "fieldname": "start_date", "fieldtype": "Date", "width": 110},
        {"label": _("End Date"), "fieldname": "end_date", "fieldtype": "Date", "width": 110},
        {"label": _("Assigned Roles"), "fieldname": "assigned_roles", "fieldtype": "Data", "width": 150},
        {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 100},
    ]
    return columns, rows, _(
        "Date filters apply to assignment start dates, not attendance or payment dates. "
        "Assignments do not establish worker attendance or payroll costs."
    )
