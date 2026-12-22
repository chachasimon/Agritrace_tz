import frappe
from frappe import _
from frappe.utils import flt, get_datetime

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    prepare_filters,
)
from agritrace_tz.agritrace_tz.report.agritrace_input_consumption.agritrace_input_consumption import (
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
    filters = prepare_filters(filters, from_date, to_date, timespan)
    if not filters.get("company"):
        filters.company = frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")
    rows = execute(filters)[1]
    totals = {}
    for row in rows:
        month = get_datetime(row["posting_datetime"]).strftime("%Y-%m")
        key = (month, row["item_code"], row["stock_uom"])
        totals[key] = totals.get(key, 0) + flt(row["quantity"])
    labels = sorted({key[0] for key in totals})
    series = sorted({(key[1], key[2]) for key in totals}, key=lambda key: (key[0], key[1] or ""))
    return {
        "labels": labels,
        "datasets": [
            {"name": _("{0} ({1}) - recorded issues").format(item, uom or _("Unknown UOM")),
             "values": [totals.get((month, item, uom), 0) for month in labels]}
            for item, uom in series
        ],
    }
