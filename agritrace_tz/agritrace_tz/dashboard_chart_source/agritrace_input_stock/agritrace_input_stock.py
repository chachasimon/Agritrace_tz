import frappe
from frappe import _
from frappe.utils import flt

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_inventory_value.agritrace_inventory_value import (
    inventory_rows,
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
    filters, rows = inventory_rows(
        filters, from_date, to_date, timespan, classification="Agricultural Input"
    )
    totals = {}
    for row in rows:
        if row.get("balance_qty") is None:
            frappe.throw(_("Stock quantity is unavailable for a chart row."))
        key = (row["item_code"], row.get("stock_uom"))
        totals[key] = totals.get(key, 0) + flt(row["balance_qty"])
    keys = sorted(totals, key=lambda key: (key[0], key[1] or ""))
    return {
        "labels": [f"{item} ({uom or _('Unknown UOM')})" for item, uom in keys],
        "datasets": [{
            "name": _("Classified Input Quantity (as of {0})").format(filters.to_date),
            "values": [totals[key] for key in keys],
        }],
    }
