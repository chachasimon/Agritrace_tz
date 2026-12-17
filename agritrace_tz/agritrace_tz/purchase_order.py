import frappe
from frappe.utils import flt


def validate_purchase_order(doc, method=None):

    # Farmer is required
    if not doc.custom_farmer:
        frappe.throw("Please select a Farmer.")

    # Farm is required
    if not doc.custom_farm:
        frappe.throw("Please select a Farm.")

    # Check that Farmer exists
    if not frappe.db.exists("Farmer", doc.custom_farmer):
        frappe.throw("The selected Farmer does not exist.")

    # Check that Farm exists
    if not frappe.db.exists("Farm", doc.custom_farm):
        frappe.throw("The selected Farm does not exist.")

    # Get the Farmer associated with the Farm
    farm_farmer = frappe.db.get_value(
        "Farm",
        doc.custom_farm,
        "farmer"
    )

    # Ensure the Farm belongs to the selected Farmer
    if farm_farmer != doc.custom_farmer:
        frappe.throw(
            "The selected Farm does not belong to the selected Farmer."
        )

    # Validate a selected warehouse
        # Validate a selected warehouse
    def validate_warehouse(warehouse_name):

        if not warehouse_name:
            return

        warehouse = frappe.db.get_value(
            "Warehouse",
            warehouse_name,
            [
                "custom_is_agritrace_warehouse",
                "custom_farmer",
                "custom_farm"
            ],
            as_dict=True
        )

        if not warehouse:
            frappe.throw(
                f"The selected Warehouse {warehouse_name} does not exist."
            )

        # Standard ERPNext warehouses are allowed
        if not warehouse.custom_is_agritrace_warehouse:
            return

        # Check Farmer ownership
        if warehouse.custom_farmer != doc.custom_farmer:
            frappe.throw(
                "The selected Warehouse does not belong to this Farmer."
            )

        # Check Farm ownership
        if warehouse.custom_farm != doc.custom_farm:
            frappe.throw(
                "The selected Warehouse does not belong to this Farm."
            )

    # Validate the default Purchase Order warehouse
    validate_warehouse(doc.set_warehouse)

       # Validate individual item warehouses and Material Requests
    for row in doc.get("items", []):

        # Validate item warehouse
        validate_warehouse(row.warehouse)

        # Validate linked Material Request
        if row.material_request:

            material_request = frappe.db.get_value(
                "Material Request",
                row.material_request,
                [
                    "material_request_type",
                    "custom_farmer",
                    "custom_farm"
                ],
                as_dict=True
            )

            if not material_request:
                frappe.throw(
                    f"Material Request {row.material_request} does not exist."
                )

            # Only Purchase Material Requests are allowed
            if material_request.material_request_type != "Purchase":
                frappe.throw(
                    "Only Purchase Material Requests can be linked "
                    "to a Purchase Order."
                )

            # Check Farmer ownership
            if material_request.custom_farmer != doc.custom_farmer:
                frappe.throw(
                    "The linked Material Request belongs to another Farmer."
                )

            # Check Farm ownership
            if material_request.custom_farm != doc.custom_farm:
                frappe.throw(
                    "The linked Material Request belongs to another Farm."
                )

            mr_item_name = getattr(row, "material_request_item", None)
            if mr_item_name:
                mr_item = frappe.db.get_value(
                    "Material Request Item",
                    mr_item_name,
                    ["qty", "ordered_qty", "item_code"],
                    as_dict=True,
                )
                if not mr_item:
                    frappe.throw(
                        f"Material Request Item {mr_item_name} does not exist."
                    )
                if mr_item.item_code != row.item_code:
                    frappe.throw(
                        "Purchase Order Item does not match the linked "
                        "Material Request Item."
                    )

                outstanding = max(
                    flt(mr_item.qty) - flt(mr_item.ordered_qty),
                    0,
                )
                if flt(row.qty) > outstanding:
                    frappe.throw(
                        "Purchase Order quantity for {0} exceeds the outstanding "
                        "Material Request quantity. Outstanding quantity: {1}."
                        .format(row.item_code, outstanding)
                    )