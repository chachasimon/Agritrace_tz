import frappe
from frappe import _
from frappe.utils import getdate

from agritrace_tz.agritrace_tz.report.farm_party_balances import execute as payable_balances
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


DOCUMENTS = (
    ("Purchase Order", "Purchase Order Item", "transaction_date"),
    ("Purchase Receipt", "Purchase Receipt Item", "posting_date"),
    ("Purchase Invoice", "Purchase Invoice Item", "posting_date"),
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    restrict_manager_farm(filters)
    if not filters.get("from_date") or not filters.get("to_date"):
        frappe.throw(_("Both document dates are required."))
    if getdate(filters.from_date) > getdate(filters.to_date):
        frappe.throw(_("Document Date From cannot be after Document Date To."))
    balance_filters = frappe._dict(
        company=filters.get("company"), from_date=filters.from_date, to_date=filters.to_date,
        farmer=filters.get("farmer"), farm=filters.get("farm"), party=filters.get("supplier"),
    )
    balances = payable_balances(balance_filters, "Payable")[1]
    for doctype, childtype, date_field in DOCUMENTS:
        if not frappe.has_permission(doctype, "read"):
            frappe.throw(_("{0} read permission is required.").format(doctype), frappe.PermissionError)
    if not frappe.has_permission("Item", "read"):
        frappe.throw(_("Item read permission is required."), frappe.PermissionError)
    currency = frappe.db.get_value("Company", filters.company, "default_currency")
    documents, items = get_documents_and_items(filters)
    rows = build_rows(documents, items, balances, currency)
    columns = [
        {"label": _("Row Type"), "fieldname": "row_type", "fieldtype": "Data", "width": 150},
        {"label": _("Date"), "fieldname": "date", "fieldtype": "Date", "width": 110},
        {"label": _("Supplier"), "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 140},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Purchase Order"), "fieldname": "purchase_order", "fieldtype": "Link", "options": "Purchase Order", "width": 150},
        {"label": _("Purchase Receipt"), "fieldname": "purchase_receipt", "fieldtype": "Link", "options": "Purchase Receipt", "width": 150},
        {"label": _("Purchase Invoice"), "fieldname": "purchase_invoice", "fieldtype": "Link", "options": "Purchase Invoice", "width": 150},
        {"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
        {"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 140},
        {"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 90},
        {"label": _("Ordered Qty"), "fieldname": "ordered_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Received Qty"), "fieldname": "received_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Billed Qty"), "fieldname": "billed_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Invoice Line Net"), "fieldname": "line_net", "fieldtype": "Currency", "options": "currency", "width": 140},
        {"label": _("Invoice Ledger Total"), "fieldname": "invoiced", "fieldtype": "Currency", "options": "currency", "width": 150},
        {"label": _("Payments / Journal Settlements"), "fieldname": "paid", "fieldtype": "Currency", "options": "currency", "width": 180},
        {"label": _("Debit Notes"), "fieldname": "credit_note", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Outstanding"), "fieldname": "outstanding", "fieldtype": "Currency", "options": "currency", "width": 130},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 90},
        {"label": _("Document Status"), "fieldname": "status", "fieldtype": "Data", "width": 145},
    ]
    return columns, rows, _(
        "Orders, physical receipts, invoice lines and invoice settlement are separate rows; "
        "orders and receipts are not expenses. Invoice line net excludes taxes and is not "
        "necessarily recognized expense; stock purchases may be capitalized. Invoice ledger "
        "totals include the whole invoice once, not an allocation to individual items. "
        "Payments and journal settlements are as of the end date. Item filters select "
        "invoices containing matching items but do not allocate their balances. Only "
        "accessible submitted documents with verified ownership are shown; document links "
        "outside the selected dates or without matching ownership are omitted."
    )


def get_documents_and_items(filters):
    documents = {}
    item_rows = {}
    for doctype, childtype, date_field in DOCUMENTS:
        conditions = {
            "company": filters.company, "docstatus": 1,
            date_field: ["between", [filters.from_date, filters.to_date]],
        }
        for field, key in (("supplier", "supplier"), ("custom_farmer", "farmer"),
                           ("custom_farm", "farm"), ("status", "status")):
            if filters.get(key):
                conditions[field] = filters[key]
        parents = frappe.get_list(
            doctype, filters=conditions,
            fields=["name", "supplier", "custom_farmer", "custom_farm", "status", date_field],
            limit_page_length=0,
        )
        farm_names = list({row.custom_farm for row in parents if row.custom_farm})
        farms = frappe.get_list(
            "Farm", filters={"name": ["in", farm_names]}, fields=["name", "farmer"], limit_page_length=0,
        ) if farm_names else []
        owners = {row.name: row.farmer for row in farms}
        documents[doctype] = {
            row.name: row for row in parents
            if row.custom_farmer and row.custom_farm and owners.get(row.custom_farm) == row.custom_farmer
        }
        fields = ["parent", "name", "idx", "item_code", "qty", "uom", "item_group"]
        if doctype == "Purchase Receipt":
            fields += ["purchase_order"]
        if doctype == "Purchase Invoice":
            fields += ["purchase_order", "purchase_receipt", "base_net_amount"]
        item_rows[doctype] = frappe.get_all(
            childtype,
            filters={"parenttype": doctype, "parentfield": "items", "docstatus": 1,
                     "parent": ["in", list(documents[doctype])]},
            fields=fields, order_by="parent asc, idx asc", limit_page_length=0,
        ) if documents[doctype] else []

    names = list({item.item_code for rows in item_rows.values() for item in rows if item.item_code})
    visible = set(frappe.get_list(
        "Item", filters={"name": ["in", names]}, pluck="name", limit_page_length=0,
    )) if names else set()
    for doctype in item_rows:
        item_rows[doctype] = [
            item for item in item_rows[doctype]
            if item.item_code in visible
            and (not filters.get("item") or item.item_code == filters.item)
            and (not filters.get("item_group") or item.item_group == filters.item_group)
        ]
    return documents, item_rows


def build_rows(documents, items, balances, currency):
    balance_by_invoice = {row["invoice"]: row for row in balances}
    rows = []
    matched_invoices = set()
    for doctype, childtype, date_field in DOCUMENTS:
        for item in items.get(doctype, []):
            parent = documents[doctype][item.parent]
            row = {
                "row_type": doctype, "date": parent.get(date_field), "supplier": parent.supplier,
                "farmer": parent.custom_farmer, "farm": parent.custom_farm, "status": parent.status,
                "item_code": item.item_code, "item_group": item.item_group, "uom": item.uom,
                "currency": currency,
            }
            if doctype == "Purchase Order":
                row.update({"purchase_order": parent.name, "ordered_qty": item.qty})
            elif doctype == "Purchase Receipt":
                row.update({"purchase_receipt": parent.name, "received_qty": item.qty})
            else:
                row.update({"purchase_invoice": parent.name, "billed_qty": item.qty, "line_net": item.base_net_amount})
                matched_invoices.add(parent.name)
            for field, reference_type in (("purchase_order", "Purchase Order"), ("purchase_receipt", "Purchase Receipt")):
                if row.get(field) or not item.get(field):
                    continue
                reference = documents[reference_type].get(item[field])
                if reference and reference.custom_farmer == parent.custom_farmer and reference.custom_farm == parent.custom_farm:
                    row[field] = reference.name
            rows.append(row)
    for name in sorted(matched_invoices):
        parent = documents["Purchase Invoice"][name]
        balance = balance_by_invoice.get(name)
        rows.append({
            "row_type": _("Invoice Settlement"), "date": parent.posting_date,
            "supplier": parent.supplier, "farmer": parent.custom_farmer, "farm": parent.custom_farm,
            "purchase_invoice": name, "status": parent.status, "currency": currency,
            **{field: balance.get(field) if balance else None for field in ("invoiced", "paid", "credit_note", "outstanding")},
        })
    return rows
