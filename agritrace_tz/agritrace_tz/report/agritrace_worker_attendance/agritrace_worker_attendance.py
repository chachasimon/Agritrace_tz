import frappe
from frappe import _
from frappe.utils import getdate

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view worker attendance."))
    restrict_manager_farm(filters)
    if not frappe.has_permission("Attendance", "report"):
        frappe.throw(_("Attendance report permission is required."), frappe.PermissionError)
    if not filters.get("from_date") or not filters.get("to_date"):
        frappe.throw(_("Both attendance dates are required."))
    if getdate(filters.from_date) > getdate(filters.to_date):
        frappe.throw(_("From Date cannot be after To Date."))

    columns = [
        {"label": _("Attendance"), "fieldname": "attendance", "fieldtype": "Link", "options": "Attendance", "width": 150},
        {"label": _("Attendance Date"), "fieldname": "attendance_date", "fieldtype": "Date", "width": 120},
        {"label": _("Worker"), "fieldname": "worker", "fieldtype": "Link", "options": "Farm Worker", "width": 150},
        {"label": _("Employee"), "fieldname": "employee", "fieldtype": "Link", "options": "Employee", "width": 150},
        {"label": _("Current Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Current Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 120},
        {"label": _("Recorded Working Hours"), "fieldname": "working_hours", "fieldtype": "Float", "width": 160},
    ]
    return columns, get_data(filters), _(
        "Only accessible submitted HRMS Attendance records for workers with "
        "consistent current Farmer and Farm links are shown. Current links do not "
        "establish the Farm where historical attendance occurred. Missing records "
        "are not assumed to be absences."
    )


def get_data(filters):
    worker_filters = {"custom_employee": ["is", "set"]}
    if filters.get("farmer"):
        worker_filters["farmer"] = filters.farmer
    if filters.get("farm"):
        worker_filters["custom_farm"] = filters.farm
    if filters.get("worker"):
        worker_filters["name"] = filters.worker
    workers = frappe.get_list(
        "Farm Worker",
        filters=worker_filters,
        fields=["name", "farmer", "custom_farm", "custom_employee"],
        limit_page_length=0,
    )
    farm_names = list({worker.custom_farm for worker in workers if worker.custom_farm})
    farms = frappe.get_list(
        "Farm",
        filters={"name": ["in", farm_names]},
        fields=["name", "farmer"],
        limit_page_length=0,
    ) if farm_names else []
    owners = {farm.name: farm.farmer for farm in farms}
    by_employee = {}
    for worker in workers:
        if not worker.farmer or owners.get(worker.custom_farm) != worker.farmer:
            continue
        if worker.custom_employee in by_employee:
            frappe.throw(_("Multiple Farm Workers are linked to the same Employee."))
        by_employee[worker.custom_employee] = worker
    if not by_employee:
        return []

    attendance = frappe.get_list(
        "Attendance",
        filters={
            "docstatus": 1,
            "employee": ["in", list(by_employee)],
            "attendance_date": ["between", [filters.from_date, filters.to_date]],
        },
        fields=["name", "employee", "attendance_date", "status", "working_hours"],
        order_by="attendance_date desc, name asc",
        limit_page_length=0,
    )
    return [
        {
            "attendance": row.name,
            "attendance_date": row.attendance_date,
            "worker": by_employee[row.employee].name,
            "employee": row.employee,
            "farmer": by_employee[row.employee].farmer,
            "farm": by_employee[row.employee].custom_farm,
            "status": row.status,
            "working_hours": row.working_hours,
        }
        for row in attendance
        if row.employee in by_employee
    ]
