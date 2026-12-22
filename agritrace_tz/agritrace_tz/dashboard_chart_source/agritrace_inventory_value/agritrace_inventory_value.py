import frappe
from frappe import _
from frappe.utils import flt, nowdate

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    prepare_filters,
)
from agritrace_tz.agritrace_tz.report.agritrace_farm_inventory_valuation.agritrace_farm_inventory_valuation import (
    execute,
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
    filters, rows = inventory_rows(filters, from_date, to_date, timespan)
    totals = {}
    currencies = set()
    for row in rows:
        if row.get("balance_value") is None or not row.get("currency"):
            frappe.throw(_("Stock value or currency is unavailable for a chart row."))
        currencies.add(row["currency"])
        totals[row["farm"]] = totals.get(row["farm"], 0) + flt(row["balance_value"])
    if len(currencies) > 1:
        frappe.throw(_("Stock values in different currencies cannot be combined."))
    labels = sorted(totals)
    if not labels:
        return {"labels": [], "datasets": []}
    currency = next(iter(currencies))
    classification = _(filters.classification) if filters.get("classification") else _("All classifications")
    return {
        "labels": labels,
        "datasets": [{
            "name": _("Stock Value - {0} ({1}, as of {2})").format(classification, currency, filters.to_date),
            "values": [totals[farm] for farm in labels],
        }],
    }


def inventory_rows(filters, from_date, to_date, timespan, classification=None):
    filters = prepare_filters(filters, from_date, to_date, timespan)
    if not filters.get("company"):
        filters.company = frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")
    if not filters.get("to_date"):
        filters.to_date = nowdate()
    if classification:
        filters.classification = classification
    rows = execute(filters)[1]
    return filters, rows
