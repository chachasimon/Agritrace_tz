import frappe

from agritrace_tz.agritrace_tz.farmer_portal import get_farmer_portal_context
from agritrace_tz.agritrace_tz.report.agritrace_farm_inventory_valuation.agritrace_farm_inventory_valuation import (
    get_consistently_owned_warehouses,
)


def get_context(context):
    portal_context = get_farmer_portal_context("/inventory", "Inventory")
    context.current_user = portal_context["current_user"]
    context.current_farmer = portal_context["current_farmer"]
    context.farmer_name = portal_context["farmer_name"]
    context.page_title = portal_context["page_title"]
    context.no_cache = 1
    context.full_width = True
    owned_warehouses = get_consistently_owned_warehouses({
        "is_group": 0,
        "custom_farm": ["is", "set"],
        "custom_farmer": context.current_farmer,
    })
    warehouses = {
        name: warehouse for name, warehouse in owned_warehouses.items()
        if warehouse.custom_farmer == context.current_farmer
    }
    context.warehouses = sorted(warehouses.values(), key=lambda row: row.name)
    context.can_view_stock = frappe.has_permission("Bin", "read")
    context.stock = []
    if context.can_view_stock and warehouses:
        bins = frappe.get_list(
            "Bin",
            filters={"warehouse": ["in", list(warehouses)]},
            fields=["warehouse", "item_code", "actual_qty", "stock_uom"],
            limit_page_length=0,
        )
        bins = [row for row in bins if row.warehouse in warehouses]
        item_names = list({row.item_code for row in bins if row.item_code})
        items = frappe.get_list(
            "Item",
            filters={"name": ["in", item_names]},
            fields=["name", "item_name"],
            limit_page_length=0,
        ) if item_names else []
        accessible_items = {item.name: item for item in items}
        context.stock = [
            {
                "warehouse": row.warehouse,
                "farm": warehouses[row.warehouse].custom_farm,
                "item_code": row.item_code,
                "item_name": accessible_items[row.item_code].item_name,
                "actual_qty": row.actual_qty,
                "stock_uom": row.stock_uom,
            }
            for row in bins
            if row.warehouse in warehouses and row.item_code in accessible_items
        ]
        context.stock.sort(key=lambda row: (row["farm"], row["warehouse"], row["item_code"]))
    context.stock_farms = sorted({row["farm"] for row in context.stock})
