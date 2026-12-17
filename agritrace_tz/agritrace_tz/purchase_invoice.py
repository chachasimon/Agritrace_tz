import frappe
from frappe.utils import flt

from agritrace_tz.agritrace_tz.worker_payroll import (
    validate_fixed_worker_invoice_route,
)
from agritrace_tz.agritrace_tz.farm_worker_payment import (
    validate_task_purchase_invoice,
)


def validate_monthly_worker_salary_invoice(doc, method=None):
    """
    Prevent duplicate monthly salary invoices for the same Farm Worker.

    Applies to Draft, Submitted and Cancelled Purchase Invoices.
    """

    if doc.custom_farm_worker_assignment:
        validate_task_purchase_invoice(doc)
        return

    # Standard Purchase Invoices are not affected.
    if not doc.custom_farm_worker and not doc.custom_salary_month:
        return

    # Both fields are required for monthly salary invoices.
    if not doc.custom_farm_worker:
        frappe.throw(
            "Please select the Farm Worker for this salary invoice."
        )

    if not doc.custom_salary_month:
        frappe.throw(
            "Please select the Salary Month for this invoice."
        )

    # Validate the linked Farm Worker.
    worker = frappe.db.get_value(
        "Farm Worker",
        doc.custom_farm_worker,
        ["worker_name", "payment_type", "supplier", "custom_employee"],
        as_dict=True
    )

    if not worker:
        frappe.throw("The selected Farm Worker does not exist.")

    if worker.payment_type != "Monthly":
        frappe.throw(
            "Monthly salary invoices can only be created "
            "for Monthly payment workers."
        )

    validate_fixed_worker_invoice_route(worker)

    if worker.supplier != doc.supplier:
        frappe.throw(
            "The Purchase Invoice Supplier must match "
            "the Supplier linked to the Farm Worker."
        )

    # Calculate the first and last day of the selected month.
    salary_month = frappe.utils.getdate(doc.custom_salary_month)
    first_day = salary_month.replace(day=1)
    last_day = frappe.utils.get_last_day(first_day)

    # Search for another invoice belonging to the same worker and month.
    filters = {
        "custom_farm_worker": doc.custom_farm_worker,
        "custom_salary_month": ["between", [first_day, last_day]],
        "docstatus": ["in", [0, 1, 2]]
    }

    # Exclude the current invoice when it is being updated or submitted.
    if doc.name:
        filters["name"] = ["!=", doc.name]

    existing_invoice = frappe.db.get_value(
        "Purchase Invoice",
        filters,
        "name"
    )

    if existing_invoice:
        frappe.throw(
            f"A salary invoice already exists for "
            f"{worker.worker_name} for "
            f"{first_day.strftime('%B %Y')}: "
            f"{existing_invoice}. "
            "Only one salary invoice is allowed per worker per month."
        )
def validate_purchase_invoice(doc, method=None):

    validate_monthly_worker_salary_invoice(doc)
    
    user = frappe.session.user
    roles = frappe.get_roles(user)

    is_farmer = "Farmer" in roles and not (
        "System Manager" in roles
        or "AgriTrace Manager" in roles
        or user == "Administrator"
    )

    # Standard ERPNext invoices from other roles remain supported.
    if not doc.custom_farmer and not doc.custom_farm:
        if is_farmer:
            frappe.throw("Please select a Farmer and Farm.")
        return

    if not doc.custom_farmer:
        frappe.throw("Please select a Farmer.")

    if not doc.custom_farm:
        frappe.throw("Please select a Farm.")

    if not frappe.db.exists("Farmer", doc.custom_farmer):
        frappe.throw("The selected Farmer does not exist.")

    farm_farmer = frappe.db.get_value(
        "Farm",
        doc.custom_farm,
        "farmer"
    )

    if not farm_farmer:
        frappe.throw("The selected Farm does not exist.")

    if farm_farmer != doc.custom_farmer:
        frappe.throw(
            "The selected Farm does not belong to the selected Farmer."
        )
        # Validate Farmer and Farm ownership of linked procurement documents.
    for row in doc.get("items") or []:
        linked_documents = [
            ("purchase_order", "Purchase Order"),
            ("purchase_receipt", "Purchase Receipt"),
        ]

        for field, doctype in linked_documents:
            reference_name = row.get(field)

            if not reference_name:
                continue

            reference = frappe.db.get_value(
                doctype,
                reference_name,
                ["custom_farmer", "custom_farm"],
                as_dict=True,
            )

            if not reference:
                frappe.throw(
                    f"The linked {doctype} {reference_name} does not exist."
                )

            if reference.custom_farmer != doc.custom_farmer:
                frappe.throw(
                    f"The linked {doctype} {reference_name} "
                    "belongs to a different Farmer."
                )

            if reference.custom_farm != doc.custom_farm:
                frappe.throw(
                    f"The linked {doctype} {reference_name} "
                    "belongs to a different Farm."
                )    

        po_detail = getattr(row, "po_detail", None)
        if po_detail:
            po_item = frappe.db.get_value(
                "Purchase Order Item",
                po_detail,
                ["parent", "item_code", "qty", "received_qty"],
                as_dict=True,
            )
            if not po_item:
                frappe.throw(
                    f"The linked Purchase Order Item {po_detail} does not exist."
                )
            if po_item.item_code != row.item_code:
                frappe.throw(
                    "Purchase Invoice Item does not match the linked "
                    "Purchase Order Item."
                )
            already_billed = frappe.db.sql(
                """
                SELECT COALESCE(SUM(pii.qty), 0)
                FROM `tabPurchase Invoice Item` pii
                INNER JOIN `tabPurchase Invoice` pi
                    ON pi.name = pii.parent
                WHERE pii.po_detail = %s
                    AND pii.parent != %s
                    AND pi.docstatus = 1
                """,
                (po_detail, doc.name or ""),
            )[0][0]
            remaining = max(
                min(flt(po_item.qty), flt(po_item.received_qty))
                - flt(already_billed),
                0,
            )
            if flt(row.qty) > remaining:
                frappe.throw(
                    "Purchase Invoice quantity for {0} exceeds the outstanding "
                    "received quantity against the Purchase Order."
                    .format(row.item_code)
                )

        pr_detail = getattr(row, "pr_detail", None)
        if pr_detail:
            pr_item = frappe.db.get_value(
                "Purchase Receipt Item",
                pr_detail,
                ["parent", "item_code", "qty"],
                as_dict=True,
            )
            if not pr_item:
                frappe.throw(
                    f"The linked Purchase Receipt Item {pr_detail} does not exist."
                )
            if pr_item.item_code != row.item_code:
                frappe.throw(
                    "Purchase Invoice Item does not match the linked "
                    "Purchase Receipt Item."
                )
            already_billed = frappe.db.sql(
                """
                SELECT COALESCE(SUM(pii.qty), 0)
                FROM `tabPurchase Invoice Item` pii
                INNER JOIN `tabPurchase Invoice` pi
                    ON pi.name = pii.parent
                WHERE pii.pr_detail = %s
                    AND pii.parent != %s
                    AND pi.docstatus = 1
                """,
                (pr_detail, doc.name or ""),
            )[0][0]
            remaining = max(
                flt(pr_item.qty) - flt(already_billed),
                0,
            )
            if flt(row.qty) > remaining:
                frappe.throw(
                    "Purchase Invoice quantity for {0} exceeds the outstanding "
                    "Purchase Receipt quantity."
                    .format(row.item_code)
                )

    # A Farmer can only create invoices for their own account.
    if is_farmer:
        linked_farmer = frappe.db.get_value(
            "Farmer",
            {"user_account": user},
            "name"
        )

        if doc.custom_farmer != linked_farmer:
            frappe.throw(
                "You can only create Purchase Invoices for your own farm."
            )