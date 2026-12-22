import frappe
from frappe import _

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    prepare_filters,
)
from agritrace_tz.agritrace_tz.report.agritrace_budget_utilization.agritrace_budget_utilization import (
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
    rows = [row for row in execute(filters)[1] if row["percentage"] is not None]
    return {
        "labels": [f"{row['budget']} - {row['budget_type']} - {row['category']}" for row in rows],
        "datasets": [{
            "name": _("Mapped % of Plan (partial; unknowns omitted)"),
            "values": [row["percentage"] for row in rows],
        }],
    }
