import frappe
from frappe import _
from frappe.utils import flt, getdate

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    prepare_filters,
)
from agritrace_tz.agritrace_tz.report.agritrace_crop_yield import agritrace_crop_yield
from agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation import agritrace_farm_ledger_allocation
from agritrace_tz.agritrace_tz.report.agritrace_farm_profitability import agritrace_farm_profitability
from agritrace_tz.agritrace_tz.report.agritrace_low_stock import agritrace_low_stock
from agritrace_tz.agritrace_tz.report.agritrace_worker_costs_by_farm import agritrace_worker_costs_by_farm
from agritrace_tz.agritrace_tz.report.agritrace_worker_payment_summary import agritrace_worker_payment_summary
from agritrace_tz.agritrace_tz.reporting_cards import sales_income_entries


@frappe.whitelist()
def get(
    chart_name=None, chart=None, no_cache=None, filters=None, from_date=None,
    to_date=None, timespan=None, time_interval=None, heatmap_year=None, refresh=None,
):
    filters = prepare_filters(filters, from_date, to_date, timespan)
    if chart_name in {"AgriTrace Farm Productivity Comparison", "AgriTrace Crop Cycle Performance"}:
        return yield_chart(filters, chart_name)
    if chart_name == "AgriTrace Outstanding Worker Payments":
        return outstanding_chart(filters)
    if chart_name == "AgriTrace Low Stock Indicators":
        if not filters.get("company"):
            filters.company = frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")
        return low_stock_chart(filters)
    if chart_name not in {
        "AgriTrace Monthly Sales Revenue", "AgriTrace Expense Distribution",
        "AgriTrace Farm Profitability Chart", "AgriTrace Worker Costs by Farm",
    }:
        frappe.throw(_("Invalid reporting chart."))
    if not filters.get("company"):
        filters.company = frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")
    currency = agritrace_farm_ledger_allocation.validate_filters(filters)
    if chart_name == "AgriTrace Monthly Sales Revenue":
        totals = {}
        for entry in sales_income_entries(filters):
            month = getdate(entry.posting_date).strftime("%Y-%m")
            totals[month] = totals.get(month, 0) + flt(entry.credit) - flt(entry.debit)
        return series(totals, _("Farm-linked Sales Invoice Income ({0}; partial)").format(currency))
    if chart_name == "AgriTrace Expense Distribution":
        totals = {}
        for row in agritrace_farm_ledger_allocation.get_data(filters, currency, group_by_detail=True):
            if row["expense"]:
                totals[row["account"]] = totals.get(row["account"], 0) + flt(row["expense"])
        return series(totals, _("Accessible Ledger Expense ({0}; partial)").format(currency))
    if chart_name == "AgriTrace Worker Costs by Farm":
        totals = {}
        for row in agritrace_worker_costs_by_farm.execute(filters)[1]:
            if row.get("farm"):
                totals[row["farm"]] = totals.get(row["farm"], 0) + flt(row["expense"])
        return series(totals, _("Mapped Payroll Accrual Expense ({0}; partial)").format(currency))
    rows = agritrace_farm_profitability.execute(filters)[1]
    totals = {
        row["farm"]: flt(row["surplus"]) for row in rows if row.get("farm")
    }
    return series(totals, _("Mapped Surplus ({0}; partial)").format(currency))


def series(totals, name):
    if not totals:
        return {"labels": [], "datasets": []}
    labels = sorted(totals)
    return {"labels": labels, "datasets": [{"name": name, "values": [totals[key] for key in labels]}]}


def yield_chart(filters, chart_name):
    rows = agritrace_crop_yield.execute(filters)[1]
    rows = [row for row in rows if row.get("yield") is not None and row.get("yield_unit")]
    units = {row["yield_unit"] for row in rows}
    unit = filters.get("yield_unit")
    if unit:
        rows = [row for row in rows if row["yield_unit"] == unit]
    elif len(units) == 1:
        unit = next(iter(units))
    else:
        return {"labels": [], "datasets": []}
    if any(not row.get("crop") for row in rows) or len({row["crop"] for row in rows}) > 1:
        return {"labels": [], "datasets": []}
    if chart_name == "AgriTrace Crop Cycle Performance":
        totals = {row["crop_cycle"]: flt(row["yield"]) for row in rows}
    else:
        farms = {}
        for row in rows:
            if not row.get("farm"):
                continue
            group = farms.setdefault(row["farm"], {"quantity": 0, "area": 0})
            group["quantity"] += flt(row["harvested"])
            group["area"] += flt(row["area"])
        totals = {farm: values["quantity"] / values["area"] for farm, values in farms.items() if values["area"] > 0}
    return series(totals, _("Recorded Yield ({0}; selected harvest period)").format(unit))


def outstanding_chart(filters):
    rows = agritrace_worker_payment_summary.execute(filters)[1]
    currencies = {row["currency"] for row in rows if row.get("currency")}
    currency = filters.get("currency")
    if currency and not frappe.db.exists("Currency", currency):
        frappe.throw(_("Select an existing currency."))
    if not currency:
        if len(currencies) > 1:
            frappe.throw(_("Select a currency to view worker payments."))
        currency = next(iter(currencies), None)
    if not currency:
        return {"labels": [], "datasets": []}
    totals = {
        row["worker"]: flt(row["outstanding"]) for row in rows
        if row.get("currency") == currency and row.get("outstanding") is not None
        and flt(row["outstanding"]) > 0
    }
    return series(totals, _("Known Outstanding ({0}; unknown balances omitted)").format(currency))


def low_stock_chart(filters):
    rows = agritrace_low_stock.execute(filters)[1]
    totals = {
        _("Below reorder level"): sum(row["status"] == _("Below reorder level") for row in rows),
        _("Reorder settings missing or zero"): sum(
            row["status"] == _("Reorder settings missing or zero") for row in rows
        ),
        _("Reorder rules require review"): sum(
            row["status"] in (_("Multiple reorder rules require review"), _("Group warehouse rule not assessed"))
            for row in rows
        ),
        _("Zero actual stock (overlaps)"): sum(row["stock_status"] == _("Zero stock") for row in rows),
    }
    if not rows:
        return {"labels": [], "datasets": []}
    return series(totals, _("Current Item/Warehouse Rows"))
