import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate
from frappe.utils.dateutils import get_from_date_from_timespan

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm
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
    filters = prepare_filters(filters, from_date, to_date, timespan)

    totals = {}
    for row in get_data(filters):
        key = (row[9], row[7])
        totals[key] = totals.get(key, 0) + flt(row[6])

    keys = sorted(totals, key=lambda key: (key[0] or "", key[1] or ""))
    return {
        "labels": [f"{crop or _('Unknown')} ({uom or _('Unknown')})" for crop, uom in keys],
        "datasets": [{"name": _("Harvest Quantity"), "values": [totals[key] for key in keys]}],
    }


def prepare_filters(filters, from_date, to_date, timespan):
    user = frappe.session.user
    if not is_privileged_user(user) and "Farmer" not in frappe.get_roles(user):
        frappe.throw(_("You are not authorized to view this chart."))

    if isinstance(filters, str):
        filters = frappe.parse_json(filters)
    if filters == []:
        filters = {}
    if filters is not None and not isinstance(filters, dict):
        frappe.throw(_("Chart filters must be an object."))

    filters = frappe._dict(filters or {})
    restrict_manager_farm(filters)
    if from_date:
        filters.from_date = from_date
    if to_date:
        filters.to_date = to_date
    if not filters.get("from_date") and not filters.get("to_date"):
        timespan = timespan or "Last Year"
        if timespan == "Select Date Range":
            frappe.throw(_("Please select a date range for the chart."))
        if timespan not in {"Last Week", "Last Month", "Last Quarter", "Last Year", "All Time"}:
            frappe.throw(_("Unsupported chart timespan."))
        filters.to_date = nowdate()
        if timespan != "All Time":
            filters.from_date = get_from_date_from_timespan(getdate(filters.to_date), timespan)

    return filters
