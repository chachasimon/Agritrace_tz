import frappe
from frappe import _
from frappe.utils import flt


def validate_sales_invoice(doc, method=None):
    validate_farmer(doc)
    validate_farm(doc)
    validate_items(doc)


def validate_farmer(doc):
    if not doc.custom_farmer:
        frappe.throw(_("Please select a Farmer."))

    farmer = frappe.db.get_value(
        "Farmer",
        doc.custom_farmer,
        ["status"],
        as_dict=True
    )

    if not farmer:
        frappe.throw(_("Selected Farmer does not exist."))

    if farmer.status != "Active":
        frappe.throw(_("Selected Farmer is not active."))


def validate_farm(doc):
    if not doc.custom_farm:
        frappe.throw(_("Please select a Farm."))

    farm_farmer = frappe.db.get_value(
        "Farm",
        doc.custom_farm,
        "farmer"
    )

    if not farm_farmer:
        frappe.throw(
            _("Selected Farm does not have a Farmer assigned.")
        )

    if farm_farmer != doc.custom_farmer:
        frappe.throw(
            _("Farm {0} does not belong to Farmer {1}.").format(
                doc.custom_farm,
                doc.custom_farmer
            )
        )

    user = frappe.session.user
    roles = frappe.get_roles(user)

    is_farmer = "Farmer" in roles and not (
        "System Manager" in roles
        or "AgriTrace Manager" in roles
        or user == "Administrator"
    )

    if is_farmer:
        linked_farmer = frappe.db.get_value(
            "Farmer",
            {"user_account": user},
            "name"
        )

        if doc.custom_farmer != linked_farmer:
            frappe.throw(
                _("You can only create Sales Invoices for your own farm.")
            )


def validate_items(doc):
    if not doc.items:
        frappe.throw(_("Please add at least one item."))

    for row in doc.items:
        validate_item_farmer(doc, row)
        validate_item_farm(doc, row)
        validate_item_crop_cycle(row)
        validate_harvest_record(row)

    validate_harvest_quantities(doc)


def validate_harvest_quantities(doc):
    # Sales returns do not reserve additional harvested quantities.
    # ERPNext handles return quantities against the original invoice.
    if doc.is_return:
        return

    harvest_rows = {}

    # Group invoice rows by Harvest Record.
    for row in doc.items:
        harvest_name = row.custom_harvest_record

        if harvest_name not in harvest_rows:
            harvest_rows[harvest_name] = []

        harvest_rows[harvest_name].append(row)

    for harvest_name, rows in harvest_rows.items():

        harvest = frappe.get_doc("Harvest Record", harvest_name)

        # Only accepted grades can be sold.
        accepted_quantity = sum(
            flt(detail.quantity)
            for detail in harvest.harvest_detail
            if detail.produce_grade in ("Grade A", "Grade B", "Grade C")
        )

        if accepted_quantity <= 0:
            frappe.throw(
                _("Harvest Record {0} has no accepted produce.")
                .format(harvest_name)
            )

        # Verify the linked Stock Entry.
        stock_entry = frappe.get_doc(
            "Stock Entry",
            harvest.stock_entry
        )

        if stock_entry.docstatus != 1:
            frappe.throw(
                _("The Stock Entry for Harvest Record {0} must be submitted.")
                .format(harvest_name)
            )

        if stock_entry.purpose != "Material Receipt":
            frappe.throw(
                _("Harvest Record {0} must be linked to a Material Receipt.")
                .format(harvest_name)
            )

        item_code = rows[0].item_code

        received_quantity = sum(
            flt(item.transfer_qty)
            for item in stock_entry.items
            if item.item_code == item_code
        )

        if abs(received_quantity - accepted_quantity) > 0.000001:
            frappe.throw(
                _("Stock Entry quantity does not match the accepted harvest quantity for {0}.")
                .format(harvest_name)
            )

        # Calculate the quantity being invoiced now.
        current_quantity = sum(
            flt(row.stock_qty)
            if flt(row.stock_qty)
            else flt(row.qty) * flt(row.conversion_factor)
            for row in rows
        )

        # Count:
        # - Normal Draft invoices
        # - Normal Submitted invoices
        # - Submitted Sales Returns (negative quantities)
        #
        # Draft and Cancelled returns must not restore stock.
        previous_quantity = frappe.db.sql("""
            SELECT COALESCE(SUM(sii.stock_qty), 0)
            FROM `tabSales Invoice Item` sii
            INNER JOIN `tabSales Invoice` si
                ON si.name = sii.parent
            WHERE sii.custom_harvest_record = %s
                AND si.name != %s
                AND (
                    (
                        si.docstatus IN (0, 1)
                        AND si.is_return = 0
                    )
                    OR
                    (
                        si.docstatus = 1
                        AND si.is_return = 1
                    )
                )
        """, (harvest_name, doc.name or ""))[0][0]

        remaining_quantity = (
            accepted_quantity - flt(previous_quantity)
        )

        if current_quantity > remaining_quantity + 0.000001:
            frappe.throw(
                _("Harvest Record {0} has only {1} {2} remaining for invoicing.")
                .format(
                    harvest_name,
                    max(remaining_quantity, 0),
                    harvest.uom
                )
            )


def validate_item_farmer(doc, row):
    if not row.custom_farmer:
        frappe.throw(
            _("Please select Farmer for Item {0}.").format(row.item_code)
        )

    if row.custom_farmer != doc.custom_farmer:
        frappe.throw(
            _("Item {0}: Farmer must match the Sales Invoice Farmer.").format(
                row.item_code
            )
        )


def validate_item_farm(doc, row):
    if not row.custom_farm:
        frappe.throw(
            _("Please select Farm for Item {0}.").format(row.item_code)
        )

    if row.custom_farm != doc.custom_farm:
        frappe.throw(
            _("Item {0}: Farm must match the Sales Invoice Farm.").format(
                row.item_code
            )
        )

    farm_farmer = frappe.db.get_value(
        "Farm",
        row.custom_farm,
        "farmer"
    )

    if farm_farmer != row.custom_farmer:
        frappe.throw(
            _("Item {0}: Selected Farm does not belong to its Farmer.").format(
                row.item_code
            )
        )


def validate_item_crop_cycle(row):
    if not row.custom_crop_cycle:
        frappe.throw(
            _("Please select Crop Cycle for Item {0}.").format(row.item_code)
        )

    cycle = frappe.db.get_value(
        "Crop Cycle",
        row.custom_crop_cycle,
        ["farmer", "farm", "crop"],
        as_dict=True
    )

    if not cycle:
        frappe.throw(_("Selected Crop Cycle does not exist."))

    if cycle.farmer != row.custom_farmer:
        frappe.throw(
            _("Item {0}: Crop Cycle belongs to another Farmer.").format(
                row.item_code
            )
        )

    if cycle.farm != row.custom_farm:
        frappe.throw(
            _("Item {0}: Crop Cycle belongs to another Farm.").format(
                row.item_code
            )
        )

    crop_item = frappe.db.get_value(
        "Crop",
        cycle.crop,
        "custom_item"
    )

    if crop_item != row.item_code:
        frappe.throw(
            _("Item {0} does not match the Crop linked to Crop Cycle {1}.").format(
                row.item_code,
                row.custom_crop_cycle
            )
        )


def validate_harvest_record(row):
    if not row.custom_harvest_record:
        frappe.throw(
            _("Please select Harvest Record for Item {0}.").format(
                row.item_code
            )
        )

    harvest = frappe.db.get_value(
        "Harvest Record",
        row.custom_harvest_record,
        [
            "farmer",
            "farm",
            "crop_cycle",
            "stock_entry",
            "total_quantity"
        ],
        as_dict=True
    )

    if not harvest:
        frappe.throw(_("Selected Harvest Record does not exist."))

    if harvest.farmer != row.custom_farmer:
        frappe.throw(
            _("Selected Harvest Record belongs to another Farmer.")
        )

    if harvest.farm != row.custom_farm:
        frappe.throw(
            _("Selected Harvest Record belongs to another Farm.")
        )

    if harvest.crop_cycle != row.custom_crop_cycle:
        frappe.throw(
            _("Selected Harvest Record belongs to another Crop Cycle.")
        )

    if not harvest.stock_entry:
        frappe.throw(
            _("Harvest Record {0} has no Stock Entry.").format(
                row.custom_harvest_record
            )
        )

    stock_entry_status = frappe.db.get_value(
        "Stock Entry",
        harvest.stock_entry,
        "docstatus"
    )

    if stock_entry_status != 1:
        frappe.throw(
            _("Stock Entry for Harvest Record {0} must be submitted first.").format(
                row.custom_harvest_record
            )
        )

    stock_item = frappe.db.get_value(
        "Stock Entry Detail",
        {
            "parent": harvest.stock_entry,
            "item_code": row.item_code
        },
        "item_code"
    )

    if not stock_item:
        frappe.throw(
            _("Item {0} is not found in the Stock Entry linked to Harvest Record {1}.").format(
                row.item_code,
                row.custom_harvest_record
            )
        )