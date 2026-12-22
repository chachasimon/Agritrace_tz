import frappe
from frappe import _
from frappe.utils import flt, getdate

from agritrace_tz.agritrace_tz.report.agritrace_crop_production_report.agritrace_crop_production_report import (
    get_data as get_harvest_rows,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    group_by = filters.get("group_by") or "Crop Cycle"
    if group_by not in {"Crop Cycle", "Harvest", "Grade", "Month"}:
        frappe.throw(_("Invalid harvest analysis grouping."))

    columns = [
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 150},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 150},
        {"label": _("Crop Cycle"), "fieldname": "crop_cycle", "fieldtype": "Link", "options": "Crop Cycle", "width": 150},
        {"label": _("Crop"), "fieldname": "crop", "fieldtype": "Link", "options": "Crop", "width": 120},
        {"label": _("Season"), "fieldname": "season", "fieldtype": "Link", "options": "Agricultural Season", "width": 130},
        {"label": _(group_by), "fieldname": "group", "fieldtype": "Data", "width": 150},
        {"label": _("Harvest Quantity"), "fieldname": "quantity", "fieldtype": "Float", "width": 140},
        {"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 100},
        {"label": _("Harvest Records"), "fieldname": "harvest_count", "fieldtype": "Int", "width": 130},
    ]
    return columns, get_data(filters, group_by), _(
        "Quantities are harvested amounts, not available stock or sold quantities. "
        "For yield per measured area, use AgriTrace Crop Yield."
    )


def get_data(filters, group_by):
    groups = {}
    for row in get_harvest_rows(filters):
        harvest, farmer, farm, cycle, harvest_date, grade, quantity, uom, _, crop, season = row
        if group_by == "Harvest":
            group = harvest
        elif group_by == "Grade":
            group = grade
        elif group_by == "Month":
            group = getdate(harvest_date).strftime("%Y-%m")
        else:
            group = cycle
        key = (farmer, farm, cycle, crop, season, group, uom)
        entry = groups.setdefault(key, {"quantity": 0, "harvests": set()})
        entry["quantity"] += flt(quantity)
        entry["harvests"].add(harvest)

    return [
        {
            "farmer": key[0],
            "farm": key[1],
            "crop_cycle": key[2],
            "crop": key[3],
            "season": key[4],
            "group": key[5],
            "quantity": value["quantity"],
            "uom": key[6],
            "harvest_count": len(value["harvests"]),
        }
        for key, value in groups.items()
    ]
