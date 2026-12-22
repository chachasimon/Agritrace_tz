import frappe
from frappe import _

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    prepare_filters,
)
from agritrace_tz.agritrace_tz.report.agritrace_worker_payment_summary.agritrace_worker_payment_summary import (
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
    rows = execute(filters)[1]
    currencies = {row["currency"] for row in rows if row["currency"]}
    if filters.get("currency"):
        if not frappe.db.exists("Currency", filters.currency):
            frappe.throw(_("Select an existing currency."))
        currency = filters.currency
    elif len(currencies) == 1:
        currency = next(iter(currencies))
    elif currencies:
        frappe.throw(_("Select a currency to view worker payments."))
    else:
        return {"labels": [], "datasets": []}
    rows = [row for row in rows if row["currency"] == currency]
    return {
        "labels": [row["worker"] for row in rows],
        "datasets": [{
            "name": _("Known Currency Owed ({0}; unknown currencies excluded)").format(currency),
            "values": [row["owed"] for row in rows],
        }],
    }
