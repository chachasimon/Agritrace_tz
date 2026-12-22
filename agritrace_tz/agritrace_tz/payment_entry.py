import frappe
from frappe import _

from agritrace_tz.agritrace_tz.worker_payroll import reject_task_invoice_settlement


def validate_farmer_payment_entry(doc, method=None):
    """Route Farmer Payment Entries to the legacy-worker or procurement validator."""

    reject_task_invoice_settlement(
        row.reference_name for row in (doc.get("references") or [])
        if row.reference_doctype == "Purchase Invoice"
    )
    user = frappe.session.user
    roles = frappe.get_roles(user)

    if (
        user == "Administrator"
        or "System Manager" in roles
        or "AgriTrace Manager" in roles
    ):
        return

    if "Farmer" not in roles:
        return

    references = doc.get("references") or []
    is_worker_invoice_payment = bool(
        references
        and all(
            row.reference_doctype == "Purchase Invoice"
            and frappe.db.get_value(
                "Purchase Invoice",
                row.reference_name,
                "custom_farm_worker",
            )
            for row in references
        )
    )

    if is_worker_invoice_payment:
        validate_farmer_salary_payment(doc, method)
        return

    validate_farmer_supplier_payment(doc)


def validate_farmer_supplier_payment(doc):
    """Validate full or partial supplier payments for normal procurement invoices."""

    user = frappe.session.user
    farmer = frappe.db.get_value(
        "Farmer",
        {"user_account": user},
        "name",
    )
    if not farmer:
        frappe.throw(
            _("Your user account is not linked to a Farmer record.")
        )

    if doc.payment_type != "Pay" or doc.party_type != "Supplier":
        frappe.throw(
            _("Farmers can only make supplier payments.")
        )
    if not doc.party:
        frappe.throw(_("Please select a Supplier."))
    if not doc.get("references"):
        frappe.throw(_("Please select a submitted Purchase Invoice to pay."))

    ownership_pairs = set()

    for row in doc.references:
        if row.reference_doctype != "Purchase Invoice":
            frappe.throw(
                _("Procurement payments can only reference Purchase Invoices.")
            )

        invoice = frappe.db.get_value(
            "Purchase Invoice",
            row.reference_name,
            [
                "docstatus",
                "supplier",
                "custom_farmer",
                "custom_farm",
                "custom_farm_worker",
                "custom_salary_month",
                "custom_farm_worker_assignment",
                "outstanding_amount",
            ],
            as_dict=True,
        )
        if not invoice or invoice.docstatus != 1:
            frappe.throw(
                _("Only submitted Purchase Invoices can be paid.")
            )
        if invoice.custom_farm_worker or invoice.custom_farm_worker_assignment:
            frappe.throw(_("Worker invoices must use their designated payment route."))
        if invoice.custom_salary_month:
            frappe.throw(
                _("Use the Farm Worker salary/payment workflow for salary invoices.")
            )
        if not invoice.custom_farmer or not invoice.custom_farm:
            frappe.throw(
                _("The Purchase Invoice must be linked to a Farmer and Farm.")
            )
        if invoice.custom_farmer != farmer:
            frappe.throw(
                _("You can only pay invoices belonging to your own Farmer account.")
            )
        if doc.party != invoice.supplier:
            frappe.throw(
                _("The payment Supplier must match the Purchase Invoice Supplier.")
            )

        farm_farmer = frappe.db.get_value(
            "Farm",
            invoice.custom_farm,
            "farmer",
        )
        if farm_farmer != farmer:
            frappe.throw(
                _("The Purchase Invoice Farm does not belong to your Farmer account.")
            )

        if row.allocated_amount <= 0:
            frappe.throw(
                _("A procurement payment allocation must be greater than zero.")
            )
        if row.allocated_amount > frappe.utils.flt(invoice.outstanding_amount):
            frappe.throw(
                _("Payment allocation exceeds the outstanding amount of Purchase Invoice {0}.")
                .format(invoice.name)
            )

        ownership_pairs.add((invoice.custom_farmer, invoice.custom_farm))

    if len(ownership_pairs) != 1:
        frappe.throw(
            _("A procurement Payment Entry cannot combine different Farmers or Farms.")
        )

    verified_farmer, verified_farm = next(iter(ownership_pairs))
    if doc.custom_farmer and doc.custom_farmer != verified_farmer:
        frappe.throw(_("The selected Farmer does not match the Purchase Invoice."))
    if doc.custom_farm and doc.custom_farm != verified_farm:
        frappe.throw(_("The selected Farm does not match the Purchase Invoice."))

    doc.custom_farmer = verified_farmer
    doc.custom_farm = verified_farm


def validate_farmer_salary_payment(doc, method=None):
    """
    Restrict Farmers to paying their own legacy Per Task settlements.

    Other authorized roles retain standard ERPNext behaviour.
    """

    user = frappe.session.user
    roles = frappe.get_roles(user)

    # System administrators and AgriTrace Managers retain
    # their normal ERPNext Payment Entry functionality.
    if (
        user == "Administrator"
        or "System Manager" in roles
        or "AgriTrace Manager" in roles
    ):
        return

    # Apply these restrictions only to Farmers.
    if "Farmer" not in roles:
        return

    # A Farmer must have a linked Farmer record.
    farmer = frappe.db.get_value(
        "Farmer",
        {"user_account": user},
        "name"
    )

    if not farmer:
        frappe.throw(
            _("Your user account is not linked to a Farmer record.")
        )

    # Farmers may only make supplier payments.
    if doc.payment_type != "Pay" or doc.party_type != "Supplier":
        frappe.throw(
            _("Farmers can only make payments to Farm Workers.")
        )

    if not doc.party:
        frappe.throw(
            _("Please select the Farm Worker's Supplier.")
        )

    references = doc.get("references") or []

    if not references:
        frappe.throw(
            _("Please select a Farm Worker settlement Purchase Invoice to pay.")
        )

    invoice_ownership = []

    for row in references:

        # Reject every reference that is not a Purchase Invoice.
        if row.reference_doctype != "Purchase Invoice":
            frappe.throw(
                _("Farmers can only pay eligible Farm Worker settlement invoices.")
            )

        if not row.reference_name:
            frappe.throw(
                _("A Purchase Invoice reference is missing.")
            )

        invoice = frappe.db.get_value(
            "Purchase Invoice",
            row.reference_name,
            [
                "docstatus",
                "supplier",
                "custom_farmer",
                "custom_farm",
                "custom_farm_worker",
                "custom_salary_month",
                "custom_farm_worker_assignment",
            ],
            as_dict=True
        )

        if not invoice or invoice.docstatus != 1:
            frappe.throw(
                _("Only submitted Farm Worker settlement Purchase Invoices can be paid.")
            )

        if not invoice.custom_farm_worker or not invoice.custom_farm_worker_assignment:
            frappe.throw(
                _(
                    "The selected Purchase Invoice is not an eligible "
                    "Farm Worker settlement invoice."
                )
            )

        worker = frappe.db.get_value(
            "Farm Worker",
            invoice.custom_farm_worker,
            [
                "farmer",
                "custom_farm",
                "supplier",
                "payment_type",
                "custom_employee",
            ],
            as_dict=True
        )

        if not worker:
            frappe.throw(
                _("The Farm Worker linked to this settlement invoice does not exist.")
            )

        # Confirm the worker belongs to the logged-in Farmer.
        if worker.farmer != farmer:
            frappe.throw(
                _("You can only pay settlement invoices for your own Farm Workers.")
            )

        if invoice.custom_farmer != farmer:
            frappe.throw(
                _("The settlement invoice does not belong to your Farmer account.")
            )

        # Confirm the Supplier belongs to the linked worker.
        if worker.supplier != invoice.supplier:
            frappe.throw(
                _("The settlement invoice Supplier does not match the Farm Worker.")
            )

        if doc.party != invoice.supplier:
            frappe.throw(
                _("The selected payment Supplier does not match the worker invoice.")
            )

        if not invoice.custom_farm:
            frappe.throw(
                _("The worker invoice must be linked to a Farm.")
            )

        if worker.payment_type != "Per Task" or worker.custom_employee:
            frappe.throw(
                _("Task Purchase Invoices are only valid for non-employee Per Task workers.")
            )
        assignment = frappe.db.get_value(
            "Farm Worker Assignment",
            invoice.custom_farm_worker_assignment,
            ["worker", "farmer", "farm"],
            as_dict=True,
        )
        if (
            not assignment
            or assignment.worker != invoice.custom_farm_worker
            or assignment.farmer != invoice.custom_farmer
            or assignment.farm != invoice.custom_farm
        ):
            frappe.throw(
                _("The task invoice does not match its Farm Worker Assignment.")
            )

        # Confirm the Farm belongs to the logged-in Farmer.
        farm_farmer = frappe.db.get_value(
            "Farm",
            invoice.custom_farm,
            "farmer"
        )

        if farm_farmer != farmer:
            frappe.throw(
                _("The Farm linked to this salary invoice does not belong to you.")
            )

        invoice_ownership.append({
            "farmer": invoice.custom_farmer,
            "farm": invoice.custom_farm
        })

    # All invoices in one Payment Entry must belong to
    # the same Farmer and Farm.
    ownership_pairs = {
        (item["farmer"], item["farm"])
        for item in invoice_ownership
    }

    if len(ownership_pairs) != 1:
        frappe.throw(
            _(
                "A Payment Entry cannot combine worker settlements "
                "from different Farmers or Farms."
            )
        )

    # Do not trust ownership values entered by the user.
    # Derive them from the verified salary invoices.
    verified_farmer, verified_farm = next(iter(ownership_pairs))

    if doc.custom_farmer and doc.custom_farmer != verified_farmer:
        frappe.throw(
            _("The selected Farmer does not match the worker settlement.")
        )

    if doc.custom_farm and doc.custom_farm != verified_farm:
        frappe.throw(
            _("The selected Farm does not match the worker settlement.")
        )

    doc.custom_farmer = verified_farmer
    doc.custom_farm = verified_farm