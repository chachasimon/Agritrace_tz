import frappe
from frappe import _
from frappe.utils import flt

from agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation.agritrace_farm_ledger_allocation import (
    get_data,
    validate_filters,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    currency = validate_filters(filters)
    rows = summarize(get_data(filters, currency), currency)
    columns = [
        {"label": _("Attribution"), "fieldname": "allocation", "fieldtype": "Data", "width": 190},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Income (Partial)"), "fieldname": "income", "fieldtype": "Currency", "options": "currency", "width": 150},
        {"label": _("Expenses (Partial)"), "fieldname": "expense", "fieldtype": "Currency", "options": "currency", "width": 160},
        {"label": _("Surplus (Partial)"), "fieldname": "surplus", "fieldtype": "Currency", "options": "currency", "width": 160},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 100},
    ]
    return columns, rows, _(
        "Partial attributed income and expense General Ledger entries, grouped by Farm. "
        "Mapped surplus is not necessarily total Farm profitability. Unallocated entries "
        "are shown only when no Farmer or Farm filter is selected. Payment Entries and "
        "Period Closing Vouchers are excluded; shared, inaccessible and unmapped costs "
        "may be missing. Compare with the General Ledger before using these figures."
    )


def summarize(entries, currency):
    groups = {}
    for entry in entries:
        key = (entry["allocation"], entry.get("farmer"), entry.get("farm"))
        row = groups.setdefault(key, {
            "allocation": entry["allocation"],
            "farmer": entry.get("farmer"),
            "farm": entry.get("farm"),
            "currency": currency,
            "income": 0,
            "expense": 0,
        })
        row["income"] += flt(entry.get("income"))
        row["expense"] += flt(entry.get("expense"))
    for row in groups.values():
        row["surplus"] = row["income"] - row["expense"]
    return sorted(groups.values(), key=lambda row: (
        row["farmer"] or "", row["farm"] or "", row["allocation"]
    ))
