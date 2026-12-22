import frappe
from frappe import _
from frappe.utils import cint, flt

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.report.farm_worker_payment_register.farm_worker_payment_register import (
    execute as payment_register,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    records, register_message = get_payroll_records(filters)
    columns = [
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Worker"), "fieldname": "worker", "fieldtype": "Link", "options": "Farm Worker", "width": 140},
        {"label": _("Worker Name"), "fieldname": "worker_name", "fieldtype": "Data", "width": 150},
        {"label": _("Currency"), "fieldname": "currency_label", "fieldtype": "Data", "width": 100},
        {"label": _("Gross"), "fieldname": "gross", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Deductions"), "fieldname": "deductions", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Owed"), "fieldname": "owed", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Paid"), "fieldname": "paid", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Outstanding"), "fieldname": "outstanding", "fieldtype": "Currency", "options": "currency", "width": 130},
        {"label": _("Unknown Currency Records"), "fieldname": "unknown_currency_records", "fieldtype": "Int", "width": 170},
    ]
    return columns, summarize(records, filters), register_message + " " + _(
        "Only submitted HRMS Salary Slips are included; Salary Slip amounts include "
        "payroll adjustments already applied to the slip. Unknown-currency records "
        "are counted but never summed. Unattributable payments remain unknown."
    )


def get_payroll_records(filters):
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view worker payment summaries."))
    if not frappe.has_permission("Farm Worker", "report"):
        frappe.throw(_("Farm Worker report permission is required."), frappe.PermissionError)
    if not frappe.has_permission("Salary Slip", "read"):
        frappe.throw(_("Salary Slip read permission is required."), frappe.PermissionError)
    if not frappe.has_permission("Journal Entry", "read"):
        frappe.throw(_("Journal Entry read permission is required."), frappe.PermissionError)
    if filters.get("company") and not frappe.has_permission("Company", "read", filters.company):
        frappe.throw(_("You cannot access the selected Company."), frappe.PermissionError)
    register_result = payment_register(filters, payroll_only=True)
    records, register_message = register_result[1:3]
    validate_source_permissions(records)
    return records, register_message


def validate_source_permissions(records):
    for doctype, fieldname in (
        ("Farm Worker", "worker"), ("Salary Slip", "source_record"), ("Company", "source_company")
    ):
        names = {row.get(fieldname) for row in records}
        if None in names or "" in names:
            frappe.throw(_("Payroll records have missing source links."))
        if names:
            accessible = set(frappe.get_list(
                doctype, filters={"name": ["in", list(names)]}, pluck="name", limit_page_length=0
            ))
            if accessible != names:
                frappe.throw(_("You cannot access every payroll source record in this report."), frappe.PermissionError)
    slips = [row["source_record"] for row in records]
    if len(slips) != len(set(slips)):
        frappe.throw(_("A Salary Slip is linked to multiple Farm Workers; resolve the duplicate Employee links."))
    journals = {
        reference.strip()
        for row in records
        for reference in (row.get("payment_references") or "").split(",")
        if reference.strip()
    }
    if journals:
        accessible = set(frappe.get_list(
            "Journal Entry", filters={"name": ["in", list(journals)]}, pluck="name", limit_page_length=0
        ))
        if accessible != journals:
            frappe.throw(_("You cannot access every payroll payment record in this report."), frappe.PermissionError)


def summarize(records, filters):
    groups = {}
    for record in records:
        if record.get("amount_owed") is None:
            continue
        currency = record.get("currency")
        key = (record.get("farmer"), record.get("worker"), currency)
        row = groups.setdefault(key, {
            "farmer": record.get("farmer"), "worker": record.get("worker"),
            "worker_name": record.get("worker_name"), "currency": currency,
            "currency_label": currency or _("Unknown"),
            "gross": 0, "deductions": 0, "owed": 0, "paid": 0, "outstanding": 0,
            "unknown_currency_records": 0, "_unknown_payment": False,
        })
        if not currency:
            row["unknown_currency_records"] += 1
            continue
        row["gross"] += flt(record.get("gross_amount"))
        row["deductions"] += flt(record.get("deductions"))
        row["owed"] += flt(record.get("amount_owed"))
        if record.get("amount_paid") is None or record.get("outstanding") is None:
            row["_unknown_payment"] = True
        else:
            row["paid"] += flt(record["amount_paid"])
            row["outstanding"] += flt(record["outstanding"])

    result = []
    for row in groups.values():
        if not row["currency"]:
            for field in ("gross", "deductions", "owed", "paid", "outstanding"):
                row[field] = None
        elif row["_unknown_payment"]:
            row["paid"] = row["outstanding"] = None
        del row["_unknown_payment"]
        if cint(filters.get("outstanding_only")) and row["outstanding"] is not None and row["outstanding"] <= 0:
            continue
        result.append(row)
    return sorted(result, key=lambda row: (row["farmer"] or "", row["worker"] or "", row["currency"] or ""))
