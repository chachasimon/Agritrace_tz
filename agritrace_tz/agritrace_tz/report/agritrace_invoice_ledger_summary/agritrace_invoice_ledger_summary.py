import frappe
from frappe import _
from frappe.utils import flt, getdate

from agritrace_tz.agritrace_tz.permission import get_linked_farmer, is_privileged_user
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters=None):
    filters = frappe._dict(filters or {})
    restrict_manager_farm(filters)
    if not filters.get("company") or not filters.get("from_date") or not filters.get("to_date"):
        frappe.throw(_("Company and both posting dates are required."))
    if getdate(filters.from_date) > getdate(filters.to_date):
        frappe.throw(_("Posting Date From cannot be after Posting Date To."))

    user = frappe.session.user
    if not is_privileged_user(user):
        if "Farmer" not in frappe.get_roles(user):
            frappe.throw(_("You are not authorized to view this report."))
        farmer = get_linked_farmer(user)
        if not farmer:
            frappe.throw(_("Your user account is not linked to a Farmer record."))
        if filters.get("farmer") and filters.farmer != farmer:
            frappe.throw(_("You can only view your own farm financial records."))
        filters.farmer = farmer

    currency = frappe.db.get_value("Company", filters.company, "default_currency")
    if not currency:
        frappe.throw(_("The selected Company does not exist or has no default currency."))

    columns = [
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 150},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 150},
        {"label": _("Invoice Ledger Income"), "fieldname": "income", "fieldtype": "Currency", "options": "currency", "width": 170},
        {"label": _("Invoice Ledger Expense"), "fieldname": "expense", "fieldtype": "Currency", "options": "currency", "width": 170},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 100},
    ]
    message = _(
        "Only income and expense ledger entries from accessible submitted Sales and "
        "Purchase Invoices are included. Payroll, standalone Journal Entries and other "
        "vouchers are excluded; these figures are not total farm profit. Only invoices "
        "with an accessible Farm belonging to the selected Farmer are included."
    )
    return columns, get_data(filters, currency), message


def get_data(filters, currency):
    invoice_filters = {
        "company": filters.company,
        "docstatus": 1,
        "posting_date": ["between", [filters.from_date, filters.to_date]],
    }
    if filters.get("farmer"):
        invoice_filters["custom_farmer"] = filters.farmer
    if filters.get("farm"):
        invoice_filters["custom_farm"] = filters.farm

    invoices = {}
    for doctype in ("Sales Invoice", "Purchase Invoice"):
        for invoice in frappe.get_list(
            doctype,
            filters=invoice_filters,
            fields=["name", "custom_farmer", "custom_farm"],
            limit_page_length=0,
        ):
            if invoice.custom_farmer and invoice.custom_farm:
                invoices[(doctype, invoice.name)] = invoice

    if not invoices:
        return []

    farm_names = list({invoice.custom_farm for invoice in invoices.values()})
    farms = frappe.get_list(
        "Farm",
        filters={"name": ["in", farm_names]},
        fields=["name", "farmer"],
        limit_page_length=0,
    )
    farm_owners = {farm.name: farm.farmer for farm in farms}
    invoices = {
        key: invoice
        for key, invoice in invoices.items()
        if farm_owners.get(invoice.custom_farm) == invoice.custom_farmer
    }
    if not invoices:
        return []

    result = {}
    for doctype in ("Sales Invoice", "Purchase Invoice"):
        names = [name for kind, name in invoices if kind == doctype]
        if not names:
            continue
        entries = frappe.db.sql(
            """
            SELECT gl.voucher_no, account.root_type,
                SUM(gl.debit) AS debit, SUM(gl.credit) AS credit
            FROM `tabGL Entry` gl
            INNER JOIN `tabAccount` account ON account.name = gl.account
            WHERE gl.company = %(company)s
                AND gl.posting_date BETWEEN %(from_date)s AND %(to_date)s
                AND gl.is_cancelled = 0
                AND gl.voucher_type = %(doctype)s
                AND gl.voucher_no IN %(names)s
                AND account.root_type IN ('Income', 'Expense')
            GROUP BY gl.voucher_no, account.root_type
            """,
            {
                "company": filters.company,
                "from_date": filters.from_date,
                "to_date": filters.to_date,
                "doctype": doctype,
                "names": tuple(names),
            },
            as_dict=True,
        )
        for entry in entries:
            invoice = invoices[(doctype, entry.voucher_no)]
            key = (invoice.custom_farmer, invoice.custom_farm)
            row = result.setdefault(
                key,
                {
                    "farmer": key[0],
                    "farm": key[1],
                    "income": 0,
                    "expense": 0,
                    "currency": currency,
                },
            )
            if entry.root_type == "Income":
                row["income"] += flt(entry.credit) - flt(entry.debit)
            else:
                row["expense"] += flt(entry.debit) - flt(entry.credit)

    return [result[key] for key in sorted(result)]
