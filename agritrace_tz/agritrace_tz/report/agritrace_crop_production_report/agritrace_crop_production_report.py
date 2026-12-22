# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt
import frappe
from frappe import _
from frappe.utils import getdate

from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters=None):
    filters = frappe._dict(filters or {})

    columns = get_columns()
    data = get_data(filters)

    return columns, data


def get_columns():
    return [
        {
            "label": _("Harvest Record"),
            "fieldname": "harvest_record",
            "fieldtype": "Link",
            "options": "Harvest Record",
            "width": 160
        },
        {
            "label": _("Farmer"),
            "fieldname": "farmer",
            "fieldtype": "Link",
            "options": "Farmer",
            "width": 140
        },
        {
            "label": _("Farm"),
            "fieldname": "farm",
            "fieldtype": "Link",
            "options": "Farm",
            "width": 140
        },
        {
            "label": _("Crop Cycle"),
            "fieldname": "crop_cycle",
            "fieldtype": "Link",
            "options": "Crop Cycle",
            "width": 150
        },
        {
            "label": _("Harvest Date"),
            "fieldname": "harvest_date",
            "fieldtype": "Date",
            "width": 110
        },
        {
            "label": _("Produce Grade"),
            "fieldname": "produce_grade",
            "fieldtype": "Data",
            "width": 120
        },
        {
            "label": _("Quantity"),
            "fieldname": "quantity",
            "fieldtype": "Float",
            "width": 110
        },
        {
            "label": _("UOM"),
            "fieldname": "uom",
            "fieldtype": "Link",
            "options": "UOM",
            "width": 90
        },
        {
            "label": _("Harvest Total (All Grades, Once per Record)"),
            "fieldname": "total_quantity",
            "fieldtype": "Float",
            "width": 150
        },
        {
            "label": _("Crop"),
            "fieldname": "crop",
            "fieldtype": "Link",
            "options": "Crop",
            "width": 130
        },
        {
            "label": _("Agricultural Season"),
            "fieldname": "agricultural_season",
            "fieldtype": "Link",
            "options": "Agricultural Season",
            "width": 140
        }
    ]


def get_data(filters):
    restrict_manager_farm(filters)
    if filters.get("from_date") and filters.get("to_date"):
        if getdate(filters.from_date) > getdate(filters.to_date):
            frappe.throw(_("Harvest Date From cannot be after Harvest Date To."))

    cycle_conditions = {}
    for field in ("farmer", "farm", "crop", "agricultural_season"):
        if filters.get(field):
            cycle_conditions[field] = filters.get(field)
    if filters.get("crop_cycle"):
        cycle_conditions["name"] = filters.crop_cycle

    cycles = frappe.get_list(
        "Crop Cycle",
        filters=cycle_conditions,
        fields=["name", "crop", "agricultural_season"],
        limit_page_length=0,
    )
    cycles_by_name = {cycle.name: cycle for cycle in cycles}
    if not cycles_by_name:
        return []

    conditions = [
        ["docstatus", "=", 1],
        ["crop_cycle", "in", list(cycles_by_name)],
    ]

    for field in ["farmer", "farm"]:
        if filters.get(field):
            conditions.append([
                field,
                "=",
                filters.get(field)
            ])

    if filters.get("from_date"):
        conditions.append([
            "harvest_date",
            ">=",
            filters.get("from_date")
        ])

    if filters.get("to_date"):
        conditions.append([
            "harvest_date",
            "<=",
            filters.get("to_date")
        ])

    harvest_records = frappe.get_list(
        "Harvest Record",
        filters=conditions,
        fields=[
            "name",
            "farmer",
            "farm",
            "crop_cycle",
            "harvest_date",
            "total_quantity",
            "uom",
        ],
        order_by="harvest_date desc",
        limit_page_length=0,
    )

    if not harvest_records:
        return []

    record_names = [
        record.name for record in harvest_records
    ]

    query = """
        SELECT
            parent,
            produce_grade,
            quantity,
            uom,
            idx
        FROM `tabHarvest Detail`
        WHERE parent IN %(record_names)s
          AND parenttype = 'Harvest Record'
          AND parentfield = 'harvest_detail'
    """

    values = {
        "record_names": tuple(record_names)
    }

    if filters.get("produce_grade"):
        query += """
            AND produce_grade = %(produce_grade)s
        """
        values["produce_grade"] = filters.get("produce_grade")

    query += " ORDER BY parent ASC, idx ASC"

    harvest_details = frappe.db.sql(
        query,
        values,
        as_dict=True
    )

    details_by_parent = {}

    for detail in harvest_details:
        details_by_parent.setdefault(
            detail.parent,
            []
        ).append(detail)

    data = []

    for record in harvest_records:
        details = details_by_parent.get(
            record.name,
            []
        )

        for index, detail in enumerate(details):
            cycle = cycles_by_name[record.crop_cycle]
            data.append([
                record.name,
                record.farmer,
                record.farm,
                record.crop_cycle,
                record.harvest_date,
                detail.produce_grade,
                detail.quantity,
                detail.uom or record.uom,
                record.total_quantity if index == 0 else None,
                cycle.crop,
                cycle.agricultural_season,
            ])

    return data