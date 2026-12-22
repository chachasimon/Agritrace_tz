import frappe
from frappe import _
from frappe.utils import getdate

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    prepare_filters,
)
from agritrace_tz.agritrace_tz.report.agritrace_worker_attendance.agritrace_worker_attendance import (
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
    records = execute(filters)[1]
    totals = {}
    for record in records:
        month = getdate(record["attendance_date"]).strftime("%Y-%m")
        status = record["status"] or _("Unknown")
        key = (month, status)
        totals[key] = totals.get(key, 0) + 1
    labels = sorted({month for month, _status in totals})
    statuses = sorted({status for _month, status in totals})
    return {
        "labels": labels,
        "datasets": [
            {"name": status, "values": [totals.get((month, status), 0) for month in labels]}
            for status in statuses
        ],
    }
