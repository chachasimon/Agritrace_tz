import frappe
from frappe import _
from frappe.utils import flt

from agritrace_tz.agritrace_tz.report.agritrace_farm_stock_movement.agritrace_farm_stock_movement import (
    execute as stock_movement,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    filters.classification = "Agricultural Input"
    movements = stock_movement(filters)[1]
    rows = get_data(movements)
    columns = [
        {"label": _("Posting Date and Time"), "fieldname": "posting_datetime", "fieldtype": "Datetime", "width": 160},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 130},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 130},
        {"label": _("Activity"), "fieldname": "activity", "fieldtype": "Link", "options": "Agricultural Activity", "width": 150},
        {"label": _("Crop Cycle"), "fieldname": "crop_cycle", "fieldtype": "Link", "options": "Crop Cycle", "width": 140},
        {"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 150},
        {"label": _("Input Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
        {"label": _("Stock UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 100},
        {"label": _("Issued Quantity"), "fieldname": "quantity", "fieldtype": "Float", "width": 120},
        {"label": _("Issued Stock Value"), "fieldname": "value", "fieldtype": "Currency", "options": "currency", "width": 140},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 90},
        {"label": _("Stock Entry"), "fieldname": "stock_entry", "fieldtype": "Link", "options": "Stock Entry", "width": 150},
        {"label": _("Stock Ledger Entry"), "fieldname": "stock_ledger_entry", "fieldtype": "Link", "options": "Stock Ledger Entry", "width": 150},
    ]
    return columns, rows, _(
        "Only submitted Material Issues linked in both directions to accessible "
        "submitted Agricultural Activities are shown, for Item Groups currently "
        "classified as Agricultural Input. Dates are stock posting dates. "
        "Unlinked issues, unclassified items and returns are excluded, so this is "
        "recorded issuance rather than complete or net consumption."
    )


def get_data(movements):
    names = list({
        row["voucher_no"] for row in movements
        if row.get("voucher_type") == "Stock Entry" and row.get("voucher_no")
    })
    if not names:
        return []
    stock_entries = frappe.get_list(
        "Stock Entry",
        filters={
            "name": ["in", names], "docstatus": 1, "purpose": "Material Issue",
            "custom_agricultural_activity": ["is", "set"],
        },
        fields=["name", "custom_agricultural_activity"],
        limit_page_length=0,
    )
    entries = {entry.name: entry for entry in stock_entries}
    activity_names = list({entry.custom_agricultural_activity for entry in stock_entries})
    activities = frappe.get_list(
        "Agricultural Activity",
        filters={"name": ["in", activity_names], "docstatus": 1},
        fields=["name", "farmer", "farm", "crop_cycle", "custom_stock_entry"],
        limit_page_length=0,
    ) if activity_names else []
    activities_by_name = {activity.name: activity for activity in activities}
    result = []
    for row in movements:
        if row.get("voucher_type") != "Stock Entry":
            continue
        entry = entries.get(row.get("voucher_no"))
        activity = activities_by_name.get(entry.custom_agricultural_activity) if entry else None
        if not activity or activity.custom_stock_entry != entry.name:
            continue
        if activity.farmer != row["farmer"] or activity.farm != row["farm"]:
            frappe.throw(_("An Agricultural Activity does not match the stock movement's Farmer and Farm."))
        if row.get("out_qty") is None:
            frappe.throw(_("A stock movement is missing its issued quantity."))
        if flt(row["out_qty"]) >= 0:
            continue
        result.append({
            "posting_datetime": row["posting_datetime"], "farmer": row["farmer"], "farm": row["farm"],
            "activity": activity.name, "crop_cycle": activity.crop_cycle, "warehouse": row["warehouse"],
            "item_code": row["item_code"], "stock_uom": row["stock_uom"], "quantity": -flt(row["out_qty"]),
            "value": -flt(row["value_change"]) if row.get("value_change") is not None else None,
            "currency": row["currency"], "stock_entry": entry.name, "stock_ledger_entry": row["stock_ledger_entry"],
        })
    return result
