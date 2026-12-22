import frappe
from frappe import _
from frappe.utils import flt, today

from erpnext.stock.report.stock_projected_qty.stock_projected_qty import execute as stock_projected_qty

from agritrace_tz.agritrace_tz.report.agritrace_farm_inventory_valuation.agritrace_farm_inventory_valuation import (
    get_item_classifications,
    get_owned_warehouses,
    validate_stock_filters,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    validate_stock_filters(frappe._dict({**filters, "to_date": today()}))
    warehouses = get_owned_warehouses(filters)
    rows = []
    if warehouses:
        columns, projected = stock_projected_qty(frappe._dict(company=filters.company))
        fields = [column["fieldname"] for column in columns]
        bins = [dict(zip(fields, row)) for row in projected]
        bins = [row for row in bins if row.get("warehouse") in warehouses]
        items, classifications = get_item_classifications(
            list({row["item_code"] for row in bins if row.get("item_code")})
        )
        rules = {}
        if items:
            for rule in frappe.get_all(
                "Item Reorder",
                filters={
                    "parenttype": "Item", "parentfield": "reorder_levels",
                    "parent": ["in", list(items)], "warehouse": ["in", list(warehouses)],
                },
                fields=["parent", "warehouse", "warehouse_group"],
                limit_page_length=0,
            ):
                rules.setdefault((rule.parent, rule.warehouse), []).append(rule)
        for stock in bins:
            item = items.get(stock.get("item_code"))
            if not item:
                continue
            classification = classifications.get(item.item_group, "Classification unavailable")
            if filters.get("classification") and filters.classification != classification:
                continue
            level = flt(stock.get("re_order_level"))
            reorder_qty = flt(stock.get("re_order_qty"))
            shortage = flt(stock.get("shortage_qty"))
            actual = stock.get("actual_qty")
            zero_stock = actual is not None and flt(actual) == 0
            applicable = rules.get((stock["item_code"], stock["warehouse"]), [])
            if len(applicable) > 1:
                status = _("Multiple reorder rules require review")
            elif applicable and applicable[0].warehouse_group:
                status = _("Group warehouse rule not assessed")
            elif not applicable or (not level and not reorder_qty):
                status = _("Reorder settings missing or zero")
            elif shortage > 0:
                status = _("Below reorder level")
            elif zero_stock:
                status = _("At or above reorder level")
            else:
                continue
            warehouse = warehouses[stock["warehouse"]]
            rows.append({
                "farmer": warehouse.custom_farmer,
                "farm": warehouse.custom_farm,
                "warehouse": warehouse.name,
                "item_code": stock["item_code"],
                "classification": classification,
                "stock_uom": stock.get("stock_uom"),
                "actual_qty": stock.get("actual_qty"),
                "stock_status": _("Unknown") if actual is None else (_("Zero stock") if zero_stock else _("Stock on hand")),
                "reserved_qty": stock.get("reserved_qty"),
                "ordered_qty": stock.get("ordered_qty"),
                "projected_qty": stock.get("projected_qty"),
                "reorder_level": level if status in (_("Below reorder level"), _("At or above reorder level")) else None,
                "shortage_qty": shortage if status == _("Below reorder level") else None,
                "status": status,
            })
    columns = [
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 160},
        {"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
        {"label": _("Current Classification"), "fieldname": "classification", "fieldtype": "Data", "width": 150},
        {"label": _("Stock UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 100},
        {"label": _("Actual Qty"), "fieldname": "actual_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Stock Status"), "fieldname": "stock_status", "fieldtype": "Data", "width": 130},
        {"label": _("Reserved Qty"), "fieldname": "reserved_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Ordered Qty"), "fieldname": "ordered_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Projected Qty"), "fieldname": "projected_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Reorder Level"), "fieldname": "reorder_level", "fieldtype": "Float", "width": 120},
        {"label": _("Shortage"), "fieldname": "shortage_qty", "fieldtype": "Float", "width": 110},
        {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 200},
    ]
    return columns, rows, _(
        "Current ERPNext Stock Projected Qty for accessible, consistently owned farm "
        "warehouses. Below-reorder status uses ERPNext's projected quantity and exact "
        "warehouse reorder settings, not actual quantity alone. Missing or zero reorder "
        "settings are shown separately, not treated as low stock. Group-warehouse and "
        "duplicate rules require review. Zero actual stock is shown separately even "
        "when projected stock is above the reorder level. Only existing stock bins "
        "are covered; items without bins are not assessed."
    )
