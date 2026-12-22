import frappe
from frappe import _
from frappe.utils import escape_html, flt, getdate, today

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.report.agritrace_crop_production_report import (
    agritrace_crop_production_report,
)
from agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation import (
    agritrace_farm_ledger_allocation,
)
from agritrace_tz.agritrace_tz.report import farm_party_balances
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def get_filters(filters, include_from_date=True):
    if filters == "":
        filters = None
    elif isinstance(filters, str):
        filters = frappe.parse_json(filters)
    if filters is not None and not isinstance(filters, dict):
        frappe.throw(_("Invalid dashboard filters."))
    filters = frappe._dict(filters or {})
    filters.to_date = filters.get("to_date") or today()
    if include_from_date:
        filters.from_date = filters.get("from_date") or getdate(filters.to_date).replace(month=1, day=1)
    if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
        frappe.throw(_("From Date cannot be after To Date."))
    return filters


def count_records(doctype, conditions, filters=None):
    filters = get_filters(filters)
    restrict_manager_farm(filters)
    if not frappe.has_permission(doctype, "read"):
        frappe.throw(_("{0} read permission is required.").format(doctype), frappe.PermissionError)
    farm = filters.get("farm")
    if farm:
        if doctype == "Farmer":
            farms = frappe.get_list("Farm", filters={"name": farm}, fields=["farmer"], limit_page_length=0)
            conditions["name"] = ["in", [row.farmer for row in farms if row.farmer]]
        elif doctype == "Farm":
            conditions["name"] = farm
        else:
            conditions["farm"] = farm
    result = frappe.get_list(doctype, filters=conditions, fields=[{"COUNT": "*", "as": "result"}], order_by=None)
    return {"value": result[0].result if result else 0}


@frappe.whitelist()
def registered_farmers(filters=None):
    return count_records("Farmer", {}, filters)


@frappe.whitelist()
def active_farms(filters=None):
    return count_records("Farm", {"status": "Active"}, filters)


@frappe.whitelist()
def active_crop_cycles(filters=None):
    return count_records("Crop Cycle", {"status": ["in", ["Planted", "Growing", "Harvesting"]]}, filters)


def financial_filters(filters, include_from_date=True):
    filters = get_filters(filters, include_from_date)
    filters.company = (
        filters.get("company") or frappe.defaults.get_user_default("Company")
        or frappe.defaults.get_global_default("company")
    )
    if not filters.company:
        frappe.throw(_("Select a default Company for the financial dashboard."))
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view financial dashboard figures."), frappe.PermissionError)
    if not frappe.has_permission("Company", "read", filters.company):
        frappe.throw(_("You cannot access the selected Company."), frappe.PermissionError)
    if frappe.db.get_value("Company", filters.company, "default_currency") != "TZS":
        frappe.throw(_("The financial dashboard requires a Company with TZS as its currency."))
    return filters


@frappe.whitelist()
def harvested_production(filters=None):
    filters = get_filters(filters)
    for doctype in ("Harvest Record", "Crop Cycle"):
        if not frappe.has_permission(doctype, "read"):
            frappe.throw(_("{0} read permission is required.").format(doctype), frappe.PermissionError)
    rows = agritrace_crop_production_report.get_data(filters)
    totals = {}
    for row in rows:
        uom = row[7]
        if not uom:
            return _("Unavailable: missing UOM")
        totals[uom] = totals.get(uom, 0) + flt(row[6])
    if filters.get("uom"):
        return f"{frappe.format_value(totals.get(filters.uom, 0), {'fieldtype': 'Float'})} {escape_html(filters.uom)}"
    if len(totals) > 1:
        return _("Unavailable: mixed UOMs")
    if not totals:
        return _("No harvests")
    uom, quantity = next(iter(totals.items()))
    return f"{frappe.format_value(quantity, {'fieldtype': 'Float'})} {escape_html(uom)}"


@frappe.whitelist()
def sales_revenue(filters=None):
    filters = financial_filters(filters)
    entries = sales_income_entries(filters)
    return {"value": sum(flt(row.credit) - flt(row.debit) for row in entries)}


def sales_income_entries(filters):
    agritrace_farm_ledger_allocation.validate_filters(filters)
    for permission in ("read", "report"):
        if not frappe.has_permission("Sales Invoice", permission):
            frappe.throw(_("Sales Invoice {0} permission is required.").format(permission), frappe.PermissionError)
    invoice_filters = {
        "company": filters.company, "docstatus": 1,
        "posting_date": ["between", [filters.from_date, filters.to_date]],
    }
    if filters.get("farmer"):
        invoice_filters["custom_farmer"] = filters.farmer
    if filters.get("farm"):
        invoice_filters["custom_farm"] = filters.farm
    invoices = frappe.get_list(
        "Sales Invoice",
        filters=invoice_filters,
        fields=["name", "custom_farmer", "custom_farm"], limit_page_length=0,
    )
    farm_names = list({row.custom_farm for row in invoices if row.custom_farm})
    farms = frappe.get_list(
        "Farm", filters={"name": ["in", farm_names]}, fields=["name", "farmer"], limit_page_length=0,
    ) if farm_names else []
    owners = {row.name: row.farmer for row in farms}
    names = [row.name for row in invoices if row.custom_farmer and owners.get(row.custom_farm) == row.custom_farmer]
    if not names:
        return []
    accounts = frappe.get_list(
        "Account", filters={"company": filters.company, "root_type": "Income"},
        pluck="name", limit_page_length=0,
    )
    if not accounts:
        return []
    return frappe.get_list(
        "GL Entry",
        filters={"company": filters.company, "docstatus": 1, "is_cancelled": 0,
                 "posting_date": ["between", [filters.from_date, filters.to_date]],
                 "voucher_type": "Sales Invoice", "voucher_no": ["in", names],
                 "account": ["in", accounts]},
        fields=["name", "posting_date", "debit", "credit"], distinct=True, limit_page_length=0,
    )


@frappe.whitelist()
def mapped_expenses(filters=None):
    filters = financial_filters(filters)
    _columns, rows, _message = agritrace_farm_ledger_allocation.execute(filters)
    mapped = [row for row in rows if row["farm"]]
    if not mapped and rows:
        return _("Not allocated")
    return {"value": sum(flt(row["expense"]) for row in mapped)}


def outstanding(filters, kind):
    filters = financial_filters(filters, include_from_date=False)
    _columns, rows, _message = farm_party_balances.execute(filters, kind)
    if any(row["outstanding"] is None for row in rows):
        return _("Accounting balance unavailable")
    return {"value": sum(flt(row["outstanding"]) for row in rows)}


@frappe.whitelist()
def receivables(filters=None):
    return outstanding(filters, "Receivable")


@frappe.whitelist()
def payables(filters=None):
    return outstanding(filters, "Payable")
