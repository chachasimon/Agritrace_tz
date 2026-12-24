import frappe
from frappe.utils import getdate, nowdate

from agritrace_tz.agritrace_tz.farmer_portal import get_farmer_portal_context


def get_context(context):
    portal_context = get_farmer_portal_context("/operations", "Operations")
    context.current_user = portal_context["current_user"]
    context.current_farmer = portal_context["current_farmer"]
    context.farmer_name = portal_context["farmer_name"]
    context.page_title = portal_context["page_title"]
    context.no_cache = 1
    context.full_width = True
    context.activities = frappe.get_list(
        "Agricultural Activity",
        filters={"farmer": context.current_farmer},
        fields=[
            "name", "activity_title", "activity_type", "activity_date", "farm", "farm_plot",
            "crop_cycle", "select_lplq", "docstatus",
        ],
        order_by="activity_date desc, name asc",
        limit_page_length=0,
    )
    context.assignments = frappe.get_list(
        "Farm Worker Assignment",
        filters={"farmer": context.current_farmer},
        fields=[
            "name", "worker", "farm", "plot", "crop_cycle", "start_date", "end_date",
            "assigned_roles", "status",
        ],
        order_by="start_date desc, name asc",
        limit_page_length=0,
    )
    context.activity_farms = sorted({row.farm for row in context.activities if row.farm})
    context.assignment_farms = sorted({row.farm for row in context.assignments if row.farm})
    context.daily_approval_available = (
        "Farmer" in frappe.get_roles(context.current_user)
        and frappe.has_permission("Farm Worker", "read")
        and frappe.has_permission("Farm Worker Assignment", "write")
    )
    context.reviewable_work = (
        get_reviewable_daily_work(context.assignments, context.current_farmer)
        if context.daily_approval_available else {}
    )


def get_reviewable_daily_work(assignments, farmer):
    candidates = [row for row in assignments if row.status == "Active" and row.worker]
    if not candidates:
        return {}

    workers = frappe.get_list(
        "Farm Worker",
        filters={"farmer": farmer, "name": ["in", list({row.worker for row in candidates})]},
        fields=["name", "status", "payment_type", "custom_employee"],
        limit_page_length=0,
    )
    daily_workers = {
        row.name for row in workers
        if row.status == "Active" and row.payment_type == "Daily" and row.custom_employee
    }
    today = getdate(nowdate())
    reviewable = {}
    for row in candidates:
        if row.worker not in daily_workers:
            continue
        assignment = frappe.get_doc("Farm Worker Assignment", row.name)
        assignment.check_permission("read")
        if (
            assignment.farmer != farmer
            or assignment.worker not in daily_workers
            or assignment.status != "Active"
            or not assignment.has_permission("write")
            or not assignment.start_date
        ):
            continue
        approved_dates = {
            getdate(task.work_date)
            for task in assignment.get("custom_farm_worker_task") or []
            if task.work_date and task.farmer_approved
        }
        by_date = {}
        for task in assignment.get("custom_farm_worker_task") or []:
            if not task.work_date or task.completion_status != "Complete" or task.farmer_approved:
                continue
            work_date = getdate(task.work_date)
            if (
                work_date in approved_dates
                or work_date > today
                or work_date < getdate(assignment.start_date)
                or (assignment.end_date and work_date > getdate(assignment.end_date))
            ):
                continue
            by_date.setdefault(work_date.isoformat(), []).append(task.activity_type or "Work task")
        if by_date:
            reviewable[row.name] = [
                {"date": day, "tasks": by_date[day]} for day in sorted(by_date, reverse=True)
            ]
    return reviewable
