import frappe
from frappe import _
from frappe.utils import flt

from agritrace_tz.agritrace_tz.report.agritrace_crop_production_report.agritrace_crop_production_report import (
    get_data as get_harvest_rows,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if filters.get("produce_grade"):
        frappe.throw(_("Sales invoices are not traceable to individual harvest grades."))
    columns = [
        {"label": _("Harvest Record"), "fieldname": "harvest", "fieldtype": "Link", "options": "Harvest Record", "width": 150},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Crop Cycle"), "fieldname": "cycle", "fieldtype": "Link", "options": "Crop Cycle", "width": 140},
        {"label": _("Crop"), "fieldname": "crop", "fieldtype": "Link", "options": "Crop", "width": 120},
        {"label": _("Harvest Date"), "fieldname": "date", "fieldtype": "Date", "width": 110},
        {"label": _("Harvested Quantity"), "fieldname": "harvested", "fieldtype": "Float", "width": 140},
        {"label": _("Harvest UOM"), "fieldname": "harvest_uom", "fieldtype": "Link", "options": "UOM", "width": 110},
        {"label": _("Net Invoiced Quantity"), "fieldname": "invoiced", "fieldtype": "Float", "width": 150},
        {"label": _("Invoice Stock UOM"), "fieldname": "invoice_uom", "fieldtype": "Link", "options": "UOM", "width": 130},
    ]
    return columns, get_data(filters), _(
        "Date filters apply to the harvest date. Invoiced quantities include all "
        "accessible submitted Sales Invoices and returns linked to that harvest, "
        "regardless of invoice date. They are not delivered or available stock. "
        "Harvested quantity appears once even when invoice stock UOMs differ."
    )


def get_data(filters):
    harvest_rows = get_harvest_rows(filters)
    if not harvest_rows:
        return []
    harvest_names = {row[0] for row in harvest_rows}
    harvests = frappe.get_list(
        "Harvest Record",
        filters={"name": ["in", list(harvest_names)], "docstatus": 1},
        fields=["name", "farmer", "farm", "crop_cycle", "harvest_date", "total_quantity", "uom"],
        limit_page_length=0,
    )
    permitted_harvests = {row.name: row for row in harvests}
    crops = {row[0]: row[9] for row in harvest_rows}
    if not permitted_harvests:
        return []

    invoice_filters = {"docstatus": 1}
    if filters.get("farmer"):
        invoice_filters["custom_farmer"] = filters.farmer
    if filters.get("farm"):
        invoice_filters["custom_farm"] = filters.farm
    invoices = frappe.get_list(
        "Sales Invoice",
        filters=invoice_filters,
        fields=["name", "custom_farmer", "custom_farm"],
        limit_page_length=0,
    )
    permitted_invoices = {invoice.name: invoice for invoice in invoices}
    amounts = {}
    if permitted_invoices:
        items = frappe.db.sql(
            """
            SELECT parent, custom_harvest_record, stock_uom, stock_qty
            FROM `tabSales Invoice Item`
            WHERE parenttype = 'Sales Invoice' AND parentfield = 'items'
                AND parent IN %(invoices)s
                AND custom_harvest_record IN %(harvests)s
            """,
            {"invoices": tuple(permitted_invoices), "harvests": tuple(permitted_harvests)},
            as_dict=True,
        )
        for item in items:
            harvest = permitted_harvests[item.custom_harvest_record]
            invoice = permitted_invoices[item.parent]
            if invoice.custom_farmer != harvest.farmer or invoice.custom_farm != harvest.farm:
                frappe.throw(_("A linked Sales Invoice does not belong to the Harvest Record's Farmer and Farm."))
            key = (harvest.name, item.stock_uom)
            amounts[key] = amounts.get(key, 0) + flt(item.stock_qty)

    result = []
    for harvest in harvests:
        units = sorted(
            (uom for name, uom in amounts if name == harvest.name),
            key=lambda uom: uom or "",
        ) or [None]
        for index, unit in enumerate(units):
            result.append({
                "harvest": harvest.name,
                "farmer": harvest.farmer,
                "farm": harvest.farm,
                "cycle": harvest.crop_cycle,
                "crop": crops[harvest.name],
                "date": harvest.harvest_date,
                "harvested": harvest.total_quantity if index == 0 else None,
                "harvest_uom": harvest.uom,
                "invoiced": amounts.get((harvest.name, unit), 0),
                "invoice_uom": unit,
            })
    return result
