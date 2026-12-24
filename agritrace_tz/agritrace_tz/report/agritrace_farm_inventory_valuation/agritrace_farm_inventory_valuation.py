import frappe
from frappe import _
from frappe.utils import getdate

from erpnext.stock.report.stock_balance.stock_balance import execute as stock_balance

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm

CLASSIFICATIONS = {"Agricultural Input", "Harvested Produce", "Other"}


def execute(filters=None):
    filters = frappe._dict(filters or {})
    validate_stock_filters(filters)
    permitted = get_owned_warehouses(filters)

    rows = []
    if permitted:
        balances = stock_balance(frappe._dict(
            company=filters.company,
            from_date=filters.to_date,
            to_date=filters.to_date,
            warehouse=list(permitted),
        ))[1]
        item_names = list({row.get("item_code") for row in balances if row.get("item_code")})
        items_by_name, classifications = get_item_classifications(item_names)
        currency = frappe.db.get_value("Company", filters.company, "default_currency")
        if not currency:
            frappe.throw(_("The selected Company has no default currency."))
        for balance in balances:
            warehouse = permitted.get(balance.get("warehouse"))
            item = items_by_name.get(balance.get("item_code"))
            if not warehouse or not item:
                continue
            classification = classifications.get(item.item_group, "Classification unavailable")
            if filters.get("classification") and classification != filters.classification:
                continue
            rows.append({
                "farmer": warehouse.custom_farmer,
                "farm": warehouse.custom_farm,
                "warehouse": warehouse.name,
                "item_code": balance.get("item_code"),
                "item_name": balance.get("item_name"),
                "item_group": item.item_group,
                "classification": classification,
                "stock_uom": balance.get("stock_uom"),
                "balance_qty": balance.get("bal_qty"),
                "balance_value": balance.get("bal_val"),
                "currency": currency,
            })

    columns = [
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 160},
        {"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
        {"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 160},
        {"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 140},
        {"label": _("Current Classification"), "fieldname": "classification", "fieldtype": "Data", "width": 160},
        {"label": _("Stock UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 100},
        {"label": _("Balance Quantity"), "fieldname": "balance_qty", "fieldtype": "Float", "width": 130},
        {"label": _("Balance Value"), "fieldname": "balance_value", "fieldtype": "Currency", "options": "currency", "width": 130},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 100},
    ]
    return columns, rows, _(
        "ERPNext Stock Balance as of the selected date, limited to accessible "
        "non-group warehouses whose Farmer and Farm ownership match. Unlinked "
        "warehouses are excluded. Classification comes from the current exact Item "
        "Group, without inheriting from parent groups. Blank classifications are "
        "unclassified; inaccessible groups are unavailable. Changing a group's "
        "classification changes historical views."
    )


def validate_stock_filters(filters):
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view farm inventory reports."))
    if not filters.get("company") or not filters.get("to_date"):
        frappe.throw(_("Company and balance date are required."))
    if filters.get("classification") and filters.classification not in CLASSIFICATIONS | {
        "Unclassified", "Classification unavailable"
    }:
        frappe.throw(_("Invalid inventory classification."))
    getdate(filters.to_date)
    if not frappe.has_permission("Company", "read", filters.company):
        frappe.throw(_("You cannot access the selected Company."), frappe.PermissionError)
    if not frappe.has_permission("Stock Ledger Entry", "report"):
        frappe.throw(_("Stock Ledger Entry report permission is required."), frappe.PermissionError)


def get_owned_warehouses(filters):
    restrict_manager_farm(filters)
    warehouse_filters = {
        "company": filters.company,
        "is_group": 0,
        "custom_farm": ["is", "set"],
        "custom_farmer": ["is", "set"],
    }
    if filters.get("farm"):
        warehouse_filters["custom_farm"] = filters.farm
    if filters.get("farmer"):
        warehouse_filters["custom_farmer"] = filters.farmer
    return get_consistently_owned_warehouses(warehouse_filters)


def get_consistently_owned_warehouses(warehouse_filters):
    warehouses = frappe.get_list(
        "Warehouse",
        filters=warehouse_filters,
        fields=["name", "custom_farm", "custom_farmer"],
        limit_page_length=0,
    )
    farm_names = list({warehouse.custom_farm for warehouse in warehouses})
    farms = frappe.get_list(
        "Farm",
        filters={"name": ["in", farm_names]},
        fields=["name", "farmer"],
        limit_page_length=0,
    ) if farm_names else []
    farm_owners = {farm.name: farm.farmer for farm in farms}
    return {
        warehouse.name: warehouse
        for warehouse in warehouses
        if farm_owners.get(warehouse.custom_farm) == warehouse.custom_farmer
    }

def get_item_classifications(item_names):
    items = frappe.get_list(
        "Item", filters={"name": ["in", item_names]}, fields=["name", "item_group"], limit_page_length=0,
    ) if item_names else []
    group_names = list({item.item_group for item in items if item.item_group})
    groups = frappe.get_list(
        "Item Group",
        filters={"name": ["in", group_names]},
        fields=["name", "custom_agritrace_inventory_classification"],
        limit_page_length=0,
    ) if group_names else []
    classifications = {}
    for group in groups:
        classification = group.custom_agritrace_inventory_classification
        if classification and classification not in CLASSIFICATIONS:
            frappe.throw(_("An Item Group has an invalid inventory classification."))
        classifications[group.name] = classification or "Unclassified"
    return {item.name: item for item in items}, classifications
