import math

import frappe
from frappe import _
from frappe.utils import flt

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.report.agritrace_crop_production_report.agritrace_crop_production_report import (
    get_data as get_harvest_rows,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view crop yields."))
    if not frappe.has_permission("Harvest Record", "report"):
        frappe.throw(_("Harvest Record report permission is required."), frappe.PermissionError)
    if filters.get("produce_grade"):
        frappe.throw(_("Crop yield uses all harvest grades."))
    columns = [
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Plot"), "fieldname": "plot", "fieldtype": "Link", "options": "Farm Plot", "width": 140},
        {"label": _("Crop Cycle"), "fieldname": "crop_cycle", "fieldtype": "Link", "options": "Crop Cycle", "width": 150},
        {"label": _("Crop"), "fieldname": "crop", "fieldtype": "Link", "options": "Crop", "width": 120},
        {"label": _("Harvested Quantity"), "fieldname": "harvested", "fieldtype": "Float", "width": 140},
        {"label": _("Harvest UOM"), "fieldname": "harvest_uom", "fieldtype": "Link", "options": "UOM", "width": 110},
        {"label": _("Measured Area"), "fieldname": "area", "fieldtype": "Float", "width": 120},
        {"label": _("Area Unit"), "fieldname": "area_unit", "fieldtype": "Data", "width": 100},
        {"label": _("Yield"), "fieldname": "yield", "fieldtype": "Float", "width": 110},
        {"label": _("Yield Unit"), "fieldname": "yield_unit", "fieldtype": "Data", "width": 130},
        {"label": _("Yield Status"), "fieldname": "yield_status", "fieldtype": "Data", "width": 180},
    ]
    return columns, get_data(filters), _(
        "Yield uses the measured area recorded on each Crop Cycle, not Plot size. "
        "Missing or invalid area or harvest UOM leaves yield unknown. Date filters restrict harvests "
        "but the denominator remains the full recorded cycle area, so a filtered "
        "period is not necessarily the complete cycle yield. Units are not combined."
    )


def get_data(filters):
    harvests = get_harvest_rows(filters)
    if not harvests:
        return []
    cycle_names = list({row[3] for row in harvests})
    cycles = frappe.get_list(
        "Crop Cycle",
        filters={"name": ["in", cycle_names]},
        fields=["name", "farmer", "farm", "plot", "crop", "cultivated_area", "cultivated_area_unit"],
        limit_page_length=0,
    )
    cycles_by_name = {cycle.name: cycle for cycle in cycles}
    quantities = {}
    for row in harvests:
        cycle = cycles_by_name.get(row[3])
        if not cycle:
            continue
        if row[1] != cycle.farmer or row[2] != cycle.farm:
            frappe.throw(_("A Harvest Record does not match its Crop Cycle's Farmer and Farm."))
        key = (cycle.name, row[7])
        quantities[key] = quantities.get(key, 0) + flt(row[6])

    result = []
    for (cycle_name, uom), quantity in quantities.items():
        cycle = cycles_by_name[cycle_name]
        area = flt(cycle.cultivated_area)
        valid_area = math.isfinite(area) and area > 0 and cycle.cultivated_area_unit in {"Acre", "Hectare"}
        valid_yield = valid_area and bool(uom)
        result.append({
            "farmer": cycle.farmer,
            "farm": cycle.farm,
            "plot": cycle.plot,
            "crop_cycle": cycle.name,
            "crop": cycle.crop,
            "harvested": quantity,
            "harvest_uom": uom,
            "area": area if valid_area else None,
            "area_unit": cycle.cultivated_area_unit if valid_area else None,
            "yield": quantity / area if valid_yield else None,
            "yield_unit": f"{uom} / {cycle.cultivated_area_unit}" if valid_yield else None,
            "yield_status": (
                _("Missing or invalid area") if not valid_area
                else _("Missing harvest UOM") if not uom
                else _("Available")
            ),
        })
    return result
