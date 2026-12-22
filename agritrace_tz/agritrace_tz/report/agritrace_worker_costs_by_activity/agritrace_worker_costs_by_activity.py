import frappe
from frappe import _
from frappe.utils import getdate

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view worker activity information."), frappe.PermissionError)
    restrict_manager_farm(filters)
    for doctype, permission in (("Agricultural Activity", "report"), ("Farm Worker", "read")):
        if not frappe.has_permission(doctype, permission):
            frappe.throw(_("{0} {1} permission is required.").format(doctype, permission), frappe.PermissionError)
    if not filters.get("from_date") or not filters.get("to_date"):
        frappe.throw(_("Both activity dates are required."))
    if getdate(filters.from_date) > getdate(filters.to_date):
        frappe.throw(_("Activity Date From cannot be after Activity Date To."))
    columns = [
        {"label": _("Activity"), "fieldname": "activity", "fieldtype": "Link", "options": "Agricultural Activity", "width": 150},
        {"label": _("Activity Date"), "fieldname": "activity_date", "fieldtype": "Date", "width": 115},
        {"label": _("Activity Type"), "fieldname": "activity_type", "fieldtype": "Link", "options": "Farm Activity Type", "width": 140},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Worker"), "fieldname": "worker", "fieldtype": "Link", "options": "Farm Worker", "width": 140},
        {"label": _("Recorded Hours"), "fieldname": "hours", "fieldtype": "Float", "width": 120},
        {"label": _("Payroll Cost"), "fieldname": "payroll_cost", "fieldtype": "Currency", "width": 120},
        {"label": _("Allocation Status"), "fieldname": "allocation_status", "fieldtype": "Data", "width": 200},
    ]
    return columns, get_data(filters), _(
        "Submitted activity-worker rows and recorded hours only. Activity wages are "
        "not HRMS payroll allocations. The current system has no verified payroll "
        "allocation to an Agricultural Activity, so payroll costs are unknown, not "
        "zero, and no Salary Slip is assigned to multiple activities. Activities do "
        "not carry a reliable Company link and this is not a company payroll report."
    )


def get_data(filters):
    conditions = {"docstatus": 1, "activity_date": ["between", [filters.from_date, filters.to_date]]}
    for field in ("farmer", "farm", "activity_type"):
        if filters.get(field):
            conditions[field] = filters[field]
    activities = frappe.get_list(
        "Agricultural Activity", filters=conditions,
        fields=["name", "activity_date", "activity_type", "farmer", "farm"], limit_page_length=0,
    )
    farm_names = {row.farm for row in activities if row.farm}
    farms = frappe.get_list(
        "Farm", filters={"name": ["in", list(farm_names)]}, fields=["name", "farmer"], limit_page_length=0,
    ) if farm_names else []
    owners = {row.name: row.farmer for row in farms}
    by_name = {row.name: row for row in activities if row.farmer and owners.get(row.farm) == row.farmer}
    if not by_name:
        return []
    child_filters = {
        "parent": ["in", list(by_name)], "parenttype": "Agricultural Activity",
        "parentfield": "activity_worker", "docstatus": 1,
    }
    if filters.get("worker"):
        child_filters["worker_name"] = filters.worker
    assignments = frappe.get_all(
        "Activity Worker", filters=child_filters, fields=["parent", "worker_name", "hours_worked", "idx"],
        order_by="parent asc, idx asc", limit_page_length=0,
    )
    worker_names = {row.worker_name for row in assignments if row.worker_name}
    workers = frappe.get_list(
        "Farm Worker", filters={"name": ["in", list(worker_names)], "custom_employee": ["is", "set"]},
        fields=["name", "farmer"], limit_page_length=0,
    ) if worker_names else []
    worker_owners = {worker.name: worker.farmer for worker in workers}
    return [{
        "activity": row.parent, "activity_date": by_name[row.parent].activity_date,
        "activity_type": by_name[row.parent].activity_type, "farmer": by_name[row.parent].farmer,
        "farm": by_name[row.parent].farm, "worker": row.worker_name, "hours": row.hours_worked,
        "payroll_cost": None, "allocation_status": _("Payroll allocation unavailable"),
    } for row in assignments if worker_owners.get(row.worker_name) == by_name[row.parent].farmer]
