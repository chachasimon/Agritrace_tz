import frappe
from frappe import _
from frappe.utils import getdate

from erpnext.stock.report.stock_ledger.stock_ledger import execute as stock_ledger

from agritrace_tz.agritrace_tz.report.agritrace_farm_inventory_valuation.agritrace_farm_inventory_valuation import (
    get_item_classifications,
    get_owned_warehouses,
    validate_stock_filters,
)
from agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation.agritrace_farm_ledger_allocation import (
    get_accessible_vouchers,
    voucher_conflicts,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    validate_stock_filters(filters)
    if not filters.get("from_date"):
        frappe.throw(_("From Date is required."))
    if getdate(filters.from_date) > getdate(filters.to_date):
        frappe.throw(_("From Date cannot be after To Date."))
    warehouses = get_owned_warehouses(filters)
    rows = get_data(filters, warehouses) if warehouses else []
    columns = [
        {"label": _("Posting Date and Time"), "fieldname": "posting_datetime", "fieldtype": "Datetime", "width": 160},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 130},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 130},
        {"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 150},
        {"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
        {"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 140},
        {"label": _("Current Classification"), "fieldname": "classification", "fieldtype": "Data", "width": 160},
        {"label": _("Stock UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 100},
        {"label": _("In Quantity"), "fieldname": "in_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Out Quantity"), "fieldname": "out_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Stock Value Change"), "fieldname": "value_change", "fieldtype": "Currency", "options": "currency", "width": 140},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 90},
        {"label": _("Voucher Type"), "fieldname": "voucher_type", "fieldtype": "Link", "options": "DocType", "width": 130},
        {"label": _("Voucher"), "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 150},
        {"label": _("Stock Ledger Entry"), "fieldname": "stock_ledger_entry", "fieldtype": "Link", "options": "Stock Ledger Entry", "width": 150},
    ]
    return columns, rows, _(
        "ERPNext Stock Ledger movements only; opening rows are omitted. Accessible, "
        "consistently owned Farm warehouses, Items and vouchers are required. "
        "Transfers appear as separate warehouse movements, not consumption. "
        "Item Group classification is current, not historical."
    )


def get_data(filters, warehouses):
    entries = stock_ledger(frappe._dict(
        company=filters.company, from_date=str(getdate(filters.from_date)),
        to_date=str(getdate(filters.to_date)), warehouse=list(warehouses),
    ))[1]
    entries = [frappe._dict(entry) for entry in entries if entry.get("stock_ledger_entry")]
    item_names = list({entry.item_code for entry in entries if entry.item_code})
    items, classifications = get_item_classifications(item_names)
    vouchers = get_accessible_vouchers(entries)
    currency = frappe.db.get_value("Company", filters.company, "default_currency")
    if not currency:
        frappe.throw(_("The selected Company has no default currency."))
    result = []
    seen = set()
    for entry in entries:
        warehouse = warehouses.get(entry.warehouse)
        item = items.get(entry.item_code)
        voucher = vouchers.get((entry.voucher_type, entry.voucher_no))
        if not warehouse or not item or voucher is None:
            continue
        if voucher_conflicts(voucher, warehouse.custom_farm, warehouse.custom_farmer):
            continue
        classification = classifications.get(item.item_group, "Classification unavailable")
        if filters.get("classification") and classification != filters.classification:
            continue
        if entry.stock_ledger_entry in seen:
            frappe.throw(_("ERPNext Stock Ledger returned a duplicate Stock Ledger Entry."))
        seen.add(entry.stock_ledger_entry)
        result.append({
            "posting_datetime": entry.date,
            "farmer": warehouse.custom_farmer,
            "farm": warehouse.custom_farm,
            "warehouse": entry.warehouse,
            "item_code": entry.item_code,
            "item_group": item.item_group,
            "classification": classification,
            "stock_uom": entry.stock_uom,
            "in_qty": entry.in_qty,
            "out_qty": entry.out_qty,
            "value_change": entry.stock_value_difference,
            "currency": currency,
            "voucher_type": entry.voucher_type,
            "voucher_no": entry.voucher_no,
            "stock_ledger_entry": entry.stock_ledger_entry,
        })
    return result
