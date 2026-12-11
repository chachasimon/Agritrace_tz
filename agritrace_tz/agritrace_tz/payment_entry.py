import frappe
from frappe import _


def validate_farmer_salary_payment(doc, method=None):
    """
    Restrict Farmers to paying only their own submitted
    monthly Farm Worker salary Purchase Invoices.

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
            _("Please select a salary Purchase Invoice to pay.")
        )

    invoice_ownership = []

    for row in references:

        # Reject every reference that is not a Purchase Invoice.
        if row.reference_doctype != "Purchase Invoice":
            frappe.throw(
                _("Farmers can only pay salary Purchase Invoices.")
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
                _("Only submitted Farm Worker Purchase Invoices can be paid.")
            )

        if not invoice.custom_farm_worker or not (
            invoice.custom_salary_month
            or invoice.custom_farm_worker_assignment
        ):
            frappe.throw(
                _("The selected Purchase Invoice is not a Farm Worker settlement invoice.")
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
                _("The Farm Worker linked to this salary invoice does not exist.")
            )

        # Confirm the worker belongs to the logged-in Farmer.
        if worker.farmer != farmer:
            frappe.throw(
                _("You can only pay salary invoices for your own Farm Workers.")
            )

        if invoice.custom_farmer != farmer:
            frappe.throw(
                _("The salary invoice does not belong to your Farmer account.")
            )

        # Confirm the Supplier belongs to the linked worker.
        if worker.supplier != invoice.supplier:
            frappe.throw(
                _("The salary invoice Supplier does not match the Farm Worker.")
            )

        if doc.party != invoice.supplier:
            frappe.throw(
                _("The selected payment Supplier does not match the worker invoice.")
            )

        if not invoice.custom_farm:
            frappe.throw(
                _("The worker invoice must be linked to a Farm.")
            )

        if invoice.custom_farm_worker_assignment:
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
        else:
            if not invoice.custom_salary_month:
                frappe.throw(
                    _("The Salary Month is required for a monthly worker invoice.")
                )
            if worker.payment_type != "Monthly" or worker.custom_employee:
                frappe.throw(
                    _("Monthly Supplier invoices are only for workers not linked to HRMS payroll.")
                )
            if worker.custom_farm != invoice.custom_farm:
                frappe.throw(
                    _("The salary invoice Farm does not match the Farm assigned to the Worker.")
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
            _("A Payment Entry cannot combine salary invoices from different Farmers or Farms.")
        )

    # Do not trust ownership values entered by the user.
    # Derive them from the verified salary invoices.
    verified_farmer, verified_farm = next(iter(ownership_pairs))

    if doc.custom_farmer and doc.custom_farmer != verified_farmer:
        frappe.throw(
            _("The selected Farmer does not match the salary invoice.")
        )

    if doc.custom_farm and doc.custom_farm != verified_farm:
        frappe.throw(
            _("The selected Farm does not match the salary invoice.")
        )

    doc.custom_farmer = verified_farmer
    doc.custom_farm = verified_farm