from collections import Counter
from datetime import date
from decimal import Decimal

import frappe
from frappe import _

from agritrace_tz.agritrace_tz.farmer_portal import get_farmer_portal_context


def get_context(context):
    portal_context = get_farmer_portal_context("/reports", "Reports")
    context.current_user = portal_context["current_user"]
    context.current_farmer = portal_context["current_farmer"]
    context.farmer_name = portal_context["farmer_name"]
    context.page_title = portal_context["page_title"]
    context.no_cache = 1
    context.full_width = True

    context.from_date = frappe.form_dict.get("from_date") or ""
    context.to_date = frappe.form_dict.get("to_date") or ""
    try:
        start = date.fromisoformat(context.from_date) if context.from_date else None
        end = date.fromisoformat(context.to_date) if context.to_date else None
        if (start and start.isoformat() != context.from_date) or (end and end.isoformat() != context.to_date):
            raise ValueError
    except (TypeError, ValueError):
        frappe.throw(_("Enter valid dates in YYYY-MM-DD format."))
    if start and end and start > end:
        frappe.throw(_("From date cannot be after To date."))

    def records(doctype, date_field, fields, extra_filters=None):
        if not frappe.has_permission(doctype, "read"):
            return None
        filters = [["farmer", "=", context.current_farmer]]
        if start:
            filters.append([date_field, ">=", start])
        if end:
            filters.append([date_field, "<=", end])
        filters.extend(extra_filters or [])
        return frappe.get_list(
            doctype, filters=filters, fields=fields, limit_page_length=0
        )

    cycles = records("Crop Cycle", "planting_date", ["status"])
    harvests = records(
        "Harvest Record", "harvest_date",
        ["farm", "crop_cycle", "uom", "total_quantity"],
        [["docstatus", "=", 1]],
    )
    incomes = records("Farm Income", "income_date", ["name"])
    expenses = records("Farm Expense", "expense_date", ["name"])

    context.cycle_count = len(cycles) if cycles is not None else None
    context.cycle_statuses = (
        sorted(Counter(row.status or _("Not recorded") for row in cycles).items())
        if cycles is not None else []
    )
    context.income_count = len(incomes) if incomes is not None else None
    context.expense_count = len(expenses) if expenses is not None else None
    context.harvest_count = len(harvests) if harvests is not None else None
    grouped = {}
    for row in harvests or []:
        key = (row.farm or "", row.crop_cycle or "", row.uom or "")
        group = grouped.setdefault(
            key, {"count": 0, "total": Decimal("0"), "complete": all(key)}
        )
        group["count"] += 1
        if row.total_quantity is None:
            group["complete"] = False
        else:
            group["total"] += Decimal(str(row.total_quantity))
    context.harvest_groups = [
        {"farm": farm, "crop_cycle": cycle, "uom": uom, **group}
        for (farm, cycle, uom), group in sorted(grouped.items())
    ]
