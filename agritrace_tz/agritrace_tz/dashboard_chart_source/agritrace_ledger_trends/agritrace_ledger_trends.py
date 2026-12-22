import frappe
from frappe import _
from frappe.utils import flt

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    prepare_filters,
)
from agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation.agritrace_farm_ledger_allocation import (
    get_data,
    validate_filters,
)


@frappe.whitelist()
def get(
    chart_name=None,
    chart=None,
    no_cache=None,
    filters=None,
    from_date=None,
    to_date=None,
    timespan=None,
    time_interval=None,
    heatmap_year=None,
    refresh=None,
):
    filters = prepare_filters(filters, from_date, to_date, timespan)
    if not filters.get("company"):
        filters.company = frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")
    currency = validate_filters(filters)
    totals = {}
    for row in get_data(filters, currency, group_by_month=True):
        month = totals.setdefault(row["month"], {"income": 0, "expense": 0})
        month["income"] += flt(row["income"])
        month["expense"] += flt(row["expense"])
    labels = sorted(totals)
    if filters.get("farmer") or filters.get("farm"):
        income_label = _("Mapped Ledger Income ({0})").format(currency)
        expense_label = _("Mapped Ledger Expense ({0})").format(currency)
    else:
        income_label = _("Ledger Income ({0})").format(currency)
        expense_label = _("Ledger Expense ({0})").format(currency)
    return {
        "labels": labels,
        "datasets": [
            {"name": income_label, "values": [totals[month]["income"] for month in labels]},
            {"name": expense_label, "values": [totals[month]["expense"] for month in labels]},
        ],
    }
