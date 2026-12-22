import frappe
from frappe import _
from frappe.utils import flt, getdate

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    prepare_filters,
)
from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.report.agritrace_crop_production_report.agritrace_crop_production_report import (
    get_data,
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
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view this chart."))
    if chart_name not in {"AgriTrace Harvest Production Trends", "AgriTrace Harvest Grade Distribution"}:
        frappe.throw(_("Invalid harvest chart."))
    filters = prepare_filters(filters, from_date, to_date, timespan)
    totals = {}
    for row in get_data(filters):
        group = (
            getdate(row[4]).strftime("%Y-%m")
            if chart_name == "AgriTrace Harvest Production Trends"
            else row[5] or _("Unknown")
        )
        key = (group, row[7] or _("Unknown"))
        totals[key] = totals.get(key, 0) + flt(row[6])

    labels = sorted({group for group, _uom in totals})
    units = sorted({uom for _group, uom in totals})
    return {
        "labels": labels,
        "datasets": [
            {"name": unit, "values": [totals.get((label, unit), 0) for label in labels]}
            for unit in units
        ],
    }
