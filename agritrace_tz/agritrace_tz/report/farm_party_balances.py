import frappe
from frappe import _
from frappe.utils import flt, getdate

from erpnext.accounts.report.accounts_receivable.accounts_receivable import ReceivablePayableReport

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters, kind):
    filters = frappe._dict(filters or {})
    if kind not in ("Receivable", "Payable"):
        frappe.throw(_("Invalid balance report type."))
    doctype = "Sales Invoice" if kind == "Receivable" else "Purchase Invoice"
    party_field = "customer" if kind == "Receivable" else "supplier"
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view farm accounting balances."), frappe.PermissionError)
    restrict_manager_farm(filters)
    if not filters.get("company") or not filters.get("to_date"):
        frappe.throw(_("Company and report date are required."))
    if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
        frappe.throw(_("Invoice date from cannot be after report date."))
    if not frappe.has_permission("Company", "read", filters.company):
        frappe.throw(_("You cannot access the selected Company."), frappe.PermissionError)
    for source, permission in ((doctype, "report"), (doctype, "read"), ("Payment Ledger Entry", "read")):
        if not frappe.has_permission(source, permission):
            frappe.throw(_("{0} {1} permission is required.").format(source, permission), frappe.PermissionError)
    currency = frappe.db.get_value("Company", filters.company, "default_currency")
    if not currency:
        frappe.throw(_("The selected Company has no default currency."))

    invoice_filters = {
        "company": filters.company,
        "docstatus": 1,
        "posting_date": ["<=", filters.to_date],
    }
    if filters.get("from_date"):
        invoice_filters["posting_date"] = ["between", [filters.from_date, filters.to_date]]
    for field, key in (("custom_farmer", "farmer"), ("custom_farm", "farm"), (party_field, "party")):
        if filters.get(key):
            invoice_filters[field] = filters[key]
    invoices = frappe.get_list(
        doctype, filters=invoice_filters,
        fields=["name", "posting_date", "due_date", "custom_farmer", "custom_farm", party_field],
        limit_page_length=0,
    )
    farm_names = list({row.custom_farm for row in invoices if row.custom_farm})
    farms = frappe.get_list(
        "Farm", filters={"name": ["in", farm_names]}, fields=["name", "farmer"], limit_page_length=0,
    ) if farm_names else []
    owners = {row.name: row.farmer for row in farms}
    invoices = {
        row.name: row for row in invoices
        if row.custom_farmer and row.custom_farm and owners.get(row.custom_farm) == row.custom_farmer
    }
    rows = []
    if invoices:
        report = ReceivablePayableReport({
            "company": filters.company, "report_date": filters.to_date, "in_party_currency": 0,
        })
        naming = ["Selling Settings", "cust_master_name"] if kind == "Receivable" else [
            "Buying Settings", "supp_master_name"
        ]
        report.run({"account_type": kind, "naming_by": naming})
        rows = build_rows(invoices, report.voucher_balance.values(), doctype, party_field, currency)

    columns = [
        {"label": _("Customer") if kind == "Receivable" else _("Supplier"), "fieldname": "party", "fieldtype": "Link", "options": "Customer" if kind == "Receivable" else "Supplier", "width": 140},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Invoice"), "fieldname": "invoice", "fieldtype": "Link", "options": doctype, "width": 160},
        {"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 110},
        {"label": _("Due Date"), "fieldname": "due_date", "fieldtype": "Date", "width": 110},
        {"label": _("Invoiced (Ledger)"), "fieldname": "invoiced", "fieldtype": "Currency", "options": "currency", "width": 145},
        {"label": _("Payments / Journal Settlements"), "fieldname": "paid", "fieldtype": "Currency", "options": "currency", "width": 180},
        {"label": _("Credit / Debit Notes"), "fieldname": "credit_note", "fieldtype": "Currency", "options": "currency", "width": 150},
        {"label": _("Outstanding"), "fieldname": "outstanding", "fieldtype": "Currency", "options": "currency", "width": 140},
        {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 170},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 90},
    ]
    return columns, rows, _(
        "ERPNext Payment Ledger balances as of the report date, in Company currency. "
        "Payments and journal settlements are separate from credit or debit notes. "
        "Only accessible submitted invoices with matching Farmer and Farm ownership "
        "are shown; unallocated advances, non-invoice balances and invoices without "
        "verified ownership are excluded. Invoice date from restricts the invoice "
        "cohort and therefore does not represent the entire party balance."
    )


def build_rows(invoices, balances, doctype, party_field, currency):
    totals = {}
    for balance in balances:
        if balance.get("voucher_type") != doctype:
            continue
        invoice = invoices.get(balance.get("voucher_no"))
        if not invoice or balance.get("party") != invoice.get(party_field):
            continue
        total = totals.setdefault(invoice.name, {"invoiced": 0, "paid": 0, "credit_note": 0, "outstanding": 0})
        for field in total:
            total[field] += flt(balance.get(field))
    rows = []
    for invoice in invoices.values():
        total = totals.get(invoice.name)
        if total is None:
            status = _("Accounting balance unavailable")
        elif abs(total["outstanding"]) < 0.005:
            status = _("Settled")
        elif total["outstanding"] < 0:
            status = _("Credit balance")
        elif total["paid"] or total["credit_note"]:
            status = _("Partially settled")
        else:
            status = _("Outstanding")
        rows.append({
            "party": invoice.get(party_field), "farmer": invoice.custom_farmer,
            "farm": invoice.custom_farm, "invoice": invoice.name,
            "posting_date": invoice.posting_date, "due_date": invoice.due_date,
            "currency": currency, "status": status,
            **(total if total is not None else {field: None for field in ("invoiced", "paid", "credit_note", "outstanding")}),
        })
    return sorted(rows, key=lambda row: (str(row["posting_date"]), row["invoice"]), reverse=True)
