import json

import frappe
from frappe.utils import flt, getdate, nowdate

from agritrace_tz.agritrace_tz.worker_payroll import (
    is_legacy_per_task_work_date,
    reject_task_invoice_settlement,
    validate_task_settlement_route,
)

TASK_LABOUR_ITEM = "FARM-LABOUR-PER-TASK"


def get_assignment_payment_totals(assignment_name, for_update=False):
    """Return paid totals from legacy Journal Entries and task invoices."""

    totals = {}
    journal_query = """
        SELECT
            allocation.task_row_name,
            SUM(allocation.allocated_amount) AS amount_paid
        FROM `tabFarm Worker Payment Allocation` allocation
        INNER JOIN `tabJournal Entry` journal
            ON journal.name = allocation.parent
        WHERE
            allocation.parenttype = 'Journal Entry'
            AND allocation.parentfield =
                'custom_farm_worker_payment_allocations'
            AND allocation.farm_worker_assignment = %s
            AND journal.docstatus = 1
        GROUP BY allocation.task_row_name
    """
    if for_update:
        journal_query += " FOR UPDATE"

    journal_totals = frappe.db.sql(
        journal_query,
        (assignment_name,),
        as_dict=True
    )

    for row in journal_totals:
        totals[row.task_row_name] = flt(row.amount_paid)

    invoice_query = """
        SELECT
            invoice.name AS invoice,
            item.custom_farm_worker_task_row AS task_row_name,
            SUM(COALESCE(item.base_net_amount, item.net_amount, item.amount)) AS task_amount,
            invoice.base_grand_total AS invoice_total,
            invoice.outstanding_amount * invoice.conversion_rate AS invoice_outstanding
        FROM `tabPurchase Invoice Item` item
        INNER JOIN `tabPurchase Invoice` invoice
            ON invoice.name = item.parent
        WHERE
            item.parenttype = 'Purchase Invoice'
            AND item.parentfield = 'items'
            AND item.custom_farm_worker_assignment = %s
            AND item.custom_farm_worker_task_row IS NOT NULL
            AND invoice.docstatus = 1
        GROUP BY
            invoice.name,
            item.custom_farm_worker_task_row,
            invoice.base_grand_total,
            invoice.outstanding_amount,
            invoice.conversion_rate
    """
    if for_update:
        invoice_query += " FOR UPDATE"

    invoice_rows = frappe.db.sql(
        invoice_query,
        (assignment_name,),
        as_dict=True,
    )

    for row in invoice_rows:
        invoice_total = flt(row.invoice_total)
        if invoice_total <= 0:
            continue
        paid_ratio = min(
            max(
                (invoice_total - flt(row.invoice_outstanding)) / invoice_total,
                0,
            ),
            1,
        )
        totals[row.task_row_name] = (
            totals.get(row.task_row_name, 0)
            + flt(row.task_amount) * paid_ratio
        )

    return [
        frappe._dict(task_row_name=task_row_name, amount_paid=amount)
        for task_row_name, amount in totals.items()
    ]


def get_invoiced_task_row_names(
    assignment_name,
    exclude_invoice=None,
    for_update=False,
):
    """Return task rows reserved by a draft or submitted task invoice."""

    filters = ["invoice.docstatus IN (0, 1)"]
    values = [assignment_name]

    if exclude_invoice:
        filters.append("invoice.name != %s")
        values.append(exclude_invoice)

    query = f"""
            SELECT DISTINCT item.custom_farm_worker_task_row
            FROM `tabPurchase Invoice Item` item
            INNER JOIN `tabPurchase Invoice` invoice
                ON invoice.name = item.parent
            WHERE
                item.parenttype = 'Purchase Invoice'
                AND item.parentfield = 'items'
                AND item.custom_farm_worker_assignment = %s
                AND item.custom_farm_worker_task_row IS NOT NULL
                AND {' AND '.join(filters)}
    """
    if for_update:
        query += " FOR UPDATE"

    return set(
        frappe.db.sql(
            query,
            tuple(values),
            pluck=True,
        )
    )


def get_task_invoice_worker(assignment):
    validate_task_settlement_route(assignment)

    worker = frappe.db.get_value(
        "Farm Worker",
        assignment.worker,
        [
            "worker_name",
            "farmer",
            "supplier",
            "custom_farm",
            "status",
            "custom_employee",
        ],
        as_dict=True,
    )
    if not worker or worker.status != "Active":
        frappe.throw("The Per Task Farm Worker is missing or inactive.")
    if worker.custom_employee:
        frappe.throw(
            "Per Task workers cannot be linked to an HRMS Employee."
        )
    if worker.farmer != assignment.farmer:
        frappe.throw("Worker and Assignment Farmer do not match.")

    if not worker.supplier:
        frappe.throw(
            f"Link a Supplier to Farm Worker {assignment.worker} before "
            "generating task invoices."
        )

    supplier = frappe.db.get_value(
        "Supplier",
        worker.supplier,
        ["supplier_group", "disabled"],
        as_dict=True,
    )
    if not supplier or supplier.disabled:
        frappe.throw("The worker's Supplier is missing or disabled.")
    if supplier.supplier_group != "Farm Worker":
        frappe.throw(
            "The worker's Supplier must belong to the Farm Worker Supplier Group."
        )

    return worker


def assert_task_invoice_access(assignment):
    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    is_manager = user == "Administrator" or bool(
        {"System Manager", "AgriTrace Manager"} & roles
    )

    if is_manager:
        return
    if "Farmer" not in roles:
        frappe.throw("You are not authorized to invoice worker tasks.")

    farmer = frappe.db.get_value(
        "Farmer",
        {"user_account": user},
        "name",
    )
    if not farmer or assignment.farmer != farmer:
        frappe.throw("You are not authorized to invoice this Assignment.")


def get_task_invoice_context(assignment_name):
    if not frappe.db.exists("Farm Worker Assignment", assignment_name):
        frappe.throw("Farm Worker Assignment does not exist.")

    assignment = frappe.get_doc("Farm Worker Assignment", assignment_name)
    assert_task_invoice_access(assignment)

    if assignment.status == "Cancelled":
        frappe.throw("Cannot invoice tasks under a cancelled Assignment.")

    worker = get_task_invoice_worker(assignment)
    company = frappe.defaults.get_global_default("company")
    if not company:
        frappe.throw("Default Company is not configured.")

    item = frappe.db.get_value(
        "Item",
        TASK_LABOUR_ITEM,
        ["is_stock_item", "is_purchase_item", "disabled"],
        as_dict=True,
    )
    if not item or item.is_stock_item or not item.is_purchase_item or item.disabled:
        frappe.throw(
            f"Configure {TASK_LABOUR_ITEM} as an active, non-stock Purchase Item."
        )

    item_default = frappe.db.get_value(
        "Item Default",
        {"parent": TASK_LABOUR_ITEM, "company": company},
        ["expense_account", "buying_cost_center"],
        as_dict=True,
    )
    if not item_default or not item_default.expense_account:
        frappe.throw(
            f"Configure an Expense Account for {TASK_LABOUR_ITEM} in "
            "Item Defaults for the default Company."
        )
    if not frappe.db.exists("Account", item_default.expense_account):
        frappe.throw("The task labour Expense Account does not exist.")

    cost_center = item_default.buying_cost_center or frappe.db.get_value(
        "Company", company, "cost_center"
    )
    if not cost_center:
        frappe.throw("Configure a Cost Center for the task labour item or Company.")

    return assignment, worker, company, item_default, cost_center


@frappe.whitelist()
def get_task_invoice_details(assignment_name):
    """Return completed, unpaid task rows available for a draft invoice."""

    assignment, worker, company, item_default, cost_center = (
        get_task_invoice_context(assignment_name)
    )
    paid_by_task = {
        row.task_row_name: flt(row.amount_paid)
        for row in get_assignment_payment_totals(assignment.name)
    }
    invoiced_tasks = get_invoiced_task_row_names(assignment.name)
    tasks = []

    for task in assignment.get("custom_farm_worker_task") or []:
        if task.completion_status != "Complete":
            continue
        if task.name in invoiced_tasks:
            continue
        if not task.work_date:
            frappe.throw(f"Completed task {task.name} has no Work Date.")
        if not is_legacy_per_task_work_date(task.work_date):
            continue

        wages = flt(task.wages)
        amount_due = max(wages - paid_by_task.get(task.name, 0), 0)
        if amount_due <= 0:
            continue

        tasks.append({
            "task_row_name": task.name,
            "activity_type": task.activity_type,
            "work_date": str(task.work_date),
            "quantity_worked": flt(task.quantity_worked),
            "rate_per_task": flt(task.rate_per_task),
            "wages": wages,
            "already_paid": paid_by_task.get(task.name, 0),
            "amount_due": amount_due,
        })

    return {
        "worker": assignment.worker,
        "worker_name": worker.worker_name,
        "supplier": worker.supplier,
        "farmer": assignment.farmer,
        "farm": assignment.farm,
        "company": company,
        "tasks": tasks,
        "total": sum(task["amount_due"] for task in tasks),
    }


@frappe.whitelist()
def generate_task_purchase_invoice(assignment_name, task_row_names):
    """Create one draft Purchase Invoice for selected completed task rows."""

    if isinstance(task_row_names, str):
        task_row_names = frappe.parse_json(task_row_names)
    if not isinstance(task_row_names, list) or not task_row_names:
        frappe.throw("Select at least one completed task to invoice.")

    frappe.db.sql(
        """
        SELECT name
        FROM `tabFarm Worker Assignment`
        WHERE name = %s
        FOR UPDATE
        """,
        assignment_name,
    )
    details = get_task_invoice_details(assignment_name)
    assignment, worker, company, item_default, cost_center = (
        get_task_invoice_context(assignment_name)
    )

    selected_names = set(task_row_names)
    if len(selected_names) != len(task_row_names):
        frappe.throw("A task can only be selected once.")

    task_map = {
        task.name: task
        for task in assignment.get("custom_farm_worker_task") or []
    }
    available = {task["task_row_name"]: task for task in details["tasks"]}
    if selected_names - set(available):
        frappe.throw(
            "One or more selected tasks are incomplete, already paid, or "
            "already reserved by another Purchase Invoice."
        )

    invoice = frappe.new_doc("Purchase Invoice")
    invoice.naming_series = "ACC-PINV-.YYYY.-"
    invoice.company = company
    invoice.supplier = worker.supplier
    invoice.posting_date = nowdate()
    invoice.due_date = nowdate()
    invoice.custom_farmer = assignment.farmer
    invoice.custom_farm = assignment.farm
    invoice.custom_farm_worker = assignment.worker
    invoice.custom_farm_worker_assignment = assignment.name
    invoice.remarks = f"Approved task labour for Assignment {assignment.name}"

    for task_name in task_row_names:
        task = task_map[task_name]
        details_row = available[task_name]
        description = (
            f"Farm task labour: {task.activity_type} on {task.work_date}; "
            f"{flt(task.quantity_worked)} acres at "
            f"{flt(task.rate_per_task)} per acre."
        )
        invoice.append("items", {
            "item_code": TASK_LABOUR_ITEM,
            "item_name": "Farm Labour per Task",
            "description": description,
            "qty": 1,
            "rate": details_row["amount_due"],
            "expense_account": item_default.expense_account,
            "cost_center": cost_center,
            "custom_farm_worker_assignment": assignment.name,
            "custom_farm_worker_task_row": task.name,
        })

    invoice.run_method("set_missing_values")
    invoice.run_method("calculate_taxes_and_totals")
    invoice.insert(ignore_permissions=True)

    return {
        "name": invoice.name,
        "supplier": invoice.supplier,
        "worker": assignment.worker,
        "assignment": assignment.name,
        "task_count": len(task_row_names),
        "amount": invoice.grand_total,
        "status": invoice.status,
    }


def validate_task_purchase_invoice(doc, method=None):
    """Validate task references, balances, and duplicates on worker invoices."""

    if not doc.custom_farm_worker_assignment:
        return

    assignment_name = doc.custom_farm_worker_assignment
    if not frappe.db.exists("Farm Worker Assignment", assignment_name):
        frappe.throw("The linked Farm Worker Assignment does not exist.")

    frappe.db.sql(
        """
        SELECT name
        FROM `tabFarm Worker Assignment`
        WHERE name = %s
        FOR UPDATE
        """,
        assignment_name,
    )

    assignment = frappe.get_doc("Farm Worker Assignment", assignment_name)

    if assignment.status == "Cancelled":
        frappe.throw("Cannot invoice tasks under a cancelled Assignment.")

    worker = get_task_invoice_worker(assignment)
    if doc.custom_farm_worker != assignment.worker:
        frappe.throw("Purchase Invoice Farm Worker does not match the Assignment.")
    if doc.supplier != worker.supplier:
        frappe.throw("Purchase Invoice Supplier does not match the Farm Worker.")
    if doc.custom_farmer != assignment.farmer:
        frappe.throw("Purchase Invoice Farmer does not match the Assignment.")
    if doc.custom_farm != assignment.farm:
        frappe.throw("Purchase Invoice Farm does not match the Assignment.")
    if doc.custom_salary_month:
        frappe.throw("Task invoices must not have a Salary Month.")

    duplicate_task_rows = get_invoiced_task_row_names(
        assignment.name,
        exclude_invoice=doc.name,
        for_update=True,
    )
    paid_by_task = {
        row.task_row_name: flt(row.amount_paid)
        for row in get_assignment_payment_totals(
            assignment.name,
            for_update=True,
        )
    }
    task_map = {
        task.name: task
        for task in assignment.get("custom_farm_worker_task") or []
    }
    seen_task_rows = set()

    for row in doc.get("items") or []:
        task_name = row.custom_farm_worker_task_row
        if not task_name:
            frappe.throw(
                "Every line on a task Purchase Invoice must reference a task row."
            )
        if row.custom_farm_worker_assignment != assignment.name:
            frappe.throw("Invoice line Assignment does not match the header.")
        if task_name in seen_task_rows:
            frappe.throw("A task row cannot appear twice on one invoice.")
        seen_task_rows.add(task_name)

        task = task_map.get(task_name)
        if not task:
            frappe.throw("An invoice task row does not belong to this Assignment.")
        if task.completion_status != "Complete":
            frappe.throw("Only completed task rows can be invoiced.")
        if not is_legacy_per_task_work_date(task.work_date):
            frappe.throw("Only pre-retirement Per Task work can be invoiced.")
        if task_name in duplicate_task_rows:
            frappe.throw(
                f"Task {task_name} is already on another active Purchase Invoice."
            )
        if row.item_code != TASK_LABOUR_ITEM:
            frappe.throw(
                f"Task invoice lines must use Item {TASK_LABOUR_ITEM}."
            )

        amount_due = max(
            flt(task.wages) - paid_by_task.get(task_name, 0),
            0,
        )
        if amount_due <= 0:
            frappe.throw(f"Task {task_name} has no unpaid balance to invoice.")
        if flt(row.qty) != 1 or flt(row.rate) != amount_due:
            frappe.throw(
                f"Invoice amount for task {task_name} must equal its "
                f"unpaid balance of {amount_due:,.2f}."
            )

    if not seen_task_rows:
        frappe.throw("A task Purchase Invoice must contain at least one task.")


def recalculate_assignment_task_payments(assignment_name):
    """Recalculate task payment balances from submitted allocations."""

    if not frappe.db.exists(
        "Farm Worker Assignment",
        assignment_name
    ):
        frappe.throw("Farm Worker Assignment does not exist.")

    frappe.db.sql(
        """
        SELECT name
        FROM `tabFarm Worker Assignment`
        WHERE name = %s
        FOR UPDATE
        """,
        assignment_name,
    )

    assignment = frappe.get_doc(
        "Farm Worker Assignment",
        assignment_name
    )

    payment_totals = get_assignment_payment_totals(
        assignment_name
    )

    paid_by_task = {
        row.task_row_name: flt(row.amount_paid)
        for row in payment_totals
    }

    tasks = assignment.get("custom_farm_worker_task") or []

    for task in tasks:
        amount_paid = paid_by_task.get(task.name, 0)
        wages = flt(task.wages)

        if amount_paid <= 0:
            payment_status = "Unpaid"

        elif amount_paid >= wages and wages > 0:
            payment_status = "Paid"

        else:
            payment_status = "Partially paid"

        frappe.db.set_value(
            "Farm Worker Task",
            task.name,
            {
                "amount_paid": amount_paid,
                "payment_status": payment_status
            },
            update_modified=False
        )

def on_journal_entry_submit(doc, method=None):
    """Refresh task balances after a worker payment is submitted."""

    assignments = {
        row.farm_worker_assignment
        for row in doc.get("custom_farm_worker_payment_allocations", [])
        if row.farm_worker_assignment
    }

    for assignment_name in assignments:
        recalculate_assignment_task_payments(assignment_name)


def on_journal_entry_cancel(doc, method=None):
    """Refresh task balances after a worker payment is cancelled."""

    assignments = {
        row.farm_worker_assignment
        for row in doc.get("custom_farm_worker_payment_allocations", [])
        if row.farm_worker_assignment
    }

    for assignment_name in assignments:
        recalculate_assignment_task_payments(assignment_name)      


def on_task_purchase_invoice_submit(doc, method=None):
    if doc.custom_farm_worker_assignment:
        recalculate_assignment_task_payments(
            doc.custom_farm_worker_assignment
        )


def on_task_purchase_invoice_cancel(doc, method=None):
    if doc.custom_farm_worker_assignment:
        recalculate_assignment_task_payments(
            doc.custom_farm_worker_assignment
        )


def on_task_payment_entry_submit(doc, method=None):
    recalculate_payment_entry_task_assignments(doc)


def on_task_payment_entry_cancel(doc, method=None):
    recalculate_payment_entry_task_assignments(doc)


def recalculate_payment_entry_task_assignments(doc):
    assignments = set()
    for reference in doc.get("references") or []:
        if reference.reference_doctype != "Purchase Invoice":
            continue
        assignment = frappe.db.get_value(
            "Purchase Invoice",
            reference.reference_name,
            "custom_farm_worker_assignment",
        )
        if assignment:
            assignments.add(assignment)

    for assignment_name in assignments:
        recalculate_assignment_task_payments(assignment_name)


def validate_worker_payment_journal_entry(doc, method=None):
    """Validate AgriTrace worker-payment allocations."""

    reject_task_invoice_settlement(
        row.reference_name for row in (doc.get("accounts") or [])
        if row.reference_type == "Purchase Invoice"
    )
    allocations = doc.get("custom_farm_worker_payment_allocations") or []

    # Leave ordinary Journal Entries unaffected.
    if not allocations:
        return

    # Worker payment Journal Entries must come through
    # the controlled AgriTrace payment workflow.
    if not doc.flags.get("from_agritrace_worker_payment"):
        frappe.throw(
            "Worker payment Journal Entries must be created "
            "through the Farm Worker Assignment payment workflow."
        )

    assignment_names = {
        row.farm_worker_assignment
        for row in allocations
        if row.farm_worker_assignment
    }

    if len(assignment_names) != 1:
        frappe.throw(
            "All worker payment allocations must belong "
            "to one Farm Worker Assignment."
        )

    if any(not row.farm_worker_assignment for row in allocations):
        frappe.throw("Every allocation must have an Assignment.")

    assignment_name = next(iter(assignment_names))

    assignment = frappe.get_doc(
        "Farm Worker Assignment",
        assignment_name
    )

    # Confirm the accounting transaction belongs to this assignment.
    validate_task_settlement_route(assignment)

    if doc.custom_farmer != assignment.farmer:
        frappe.throw("Journal Entry Farmer does not match the Assignment.")

    if doc.custom_farm != assignment.farm:
        frappe.throw("Journal Entry Farm does not match the Assignment.")

    if assignment.status == "Cancelled":
        frappe.throw("Cannot pay tasks under a cancelled Assignment.")

    tasks = {
        task.name: task
        for task in assignment.get("custom_farm_worker_task", [])
    }

    # Get previous successful payments for this assignment.
    previous_payments = get_assignment_payment_totals(
        assignment_name,
        for_update=True,
    )

    paid_by_task = {
        row.task_row_name: flt(row.amount_paid)
        for row in previous_payments
    }
    invoiced_task_rows = get_invoiced_task_row_names(
        assignment_name,
        for_update=True,
    )

    new_allocations = {}

    for allocation in allocations:

        if not allocation.task_row_name:
            frappe.throw("Task Row ID is required.")

        task = tasks.get(allocation.task_row_name)

        if not task:
            frappe.throw(
                f"Task {allocation.task_row_name} "
                "does not belong to this Assignment."
            )
        if task.name in invoiced_task_rows:
            frappe.throw(
                f"Task {task.name} is reserved by a Purchase Invoice and "
                "cannot be paid through the legacy Journal Entry workflow."
            )

        if task.completion_status != "Complete":
            frappe.throw(
                "Only completed tasks can receive payments."
            )
        if not is_legacy_per_task_work_date(task.work_date):
            frappe.throw("Only pre-retirement Per Task work can be paid.")

        if not task.work_date:
            frappe.throw("Completed tasks must have a Work Date.")

        if allocation.farm_worker != assignment.worker:
            frappe.throw("Allocation Worker does not match the Assignment.")

        if allocation.activity_type != task.activity_type:
            frappe.throw("Allocation Activity Type does not match the Task.")

        if str(allocation.work_date) != str(task.work_date):
            frappe.throw("Allocation Work Date does not match the Task.")

        if flt(allocation.quantity_worked) != flt(task.quantity_worked):
            frappe.throw("Allocation quantity does not match the Task.")

        if flt(allocation.rate_per_task) != flt(task.rate_per_task):
            frappe.throw("Allocation rate does not match the Task.")

        if flt(allocation.task_wages) != flt(task.wages):
            frappe.throw("Allocation wages do not match the Task.")

        amount = flt(allocation.allocated_amount)

        if amount <= 0:
            frappe.throw("Allocated Amount must be greater than zero.")

        new_allocations[task.name] = (
            new_allocations.get(task.name, 0) + amount
        )

    # Prevent cumulative overpayment, including multiple rows
    # for the same task within this Journal Entry.
    for task_name, new_amount in new_allocations.items():

        task = tasks[task_name]

        already_paid = paid_by_task.get(task_name, 0)
        total_after_payment = already_paid + new_amount
        wages = flt(task.wages)

        if total_after_payment > wages:
            frappe.throw(
                f"Payment exceeds the outstanding wages "
                f"for task {task.activity_type}. "
                f"Outstanding balance: "
                f"{max(wages - already_paid, 0)}."
            )

@frappe.whitelist()
def create_worker_payment(
    assignment_name,
    allocations,
    payment_account,
    payment_method,
    posting_date=None
):
    """Create and submit an accounting transaction for worker payments."""

    if isinstance(allocations, str):
        allocations = json.loads(allocations)

    if not allocations:
        frappe.throw("Select at least one task to pay.")

    if payment_method not in ("Cash", "Bank"):
        frappe.throw("Payment Method must be Cash or Bank.")

    user = frappe.session.user
    roles = frappe.get_roles(user)

    # Verify that the user owns the assignment or is a manager.
    if user not in ("Administrator",) and not (
        {"System Manager", "AgriTrace Manager"} & set(roles)
    ):
        farmer = frappe.db.get_value(
            "Farmer",
            {"user_account": user},
            "name"
        )

        if not farmer:
            frappe.throw("Your account is not linked to a Farmer.")

        assignment_farmer = frappe.db.get_value(
            "Farm Worker Assignment",
            assignment_name,
            "farmer"
        )

        if assignment_farmer != farmer:
            frappe.throw("You cannot pay another Farmer's workers.")

    # Lock the assignment to prevent simultaneous overpayments.
    frappe.db.sql(
        """
        SELECT name
        FROM `tabFarm Worker Assignment`
        WHERE name = %s
        FOR UPDATE
        """,
        assignment_name
    )

    assignment = frappe.get_doc(
        "Farm Worker Assignment",
        assignment_name
    )
    validate_task_settlement_route(assignment)

    if assignment.status == "Cancelled":
        frappe.throw("Cannot pay a cancelled Assignment.")

    tasks = {
        task.name: task
        for task in assignment.get("custom_farm_worker_task", [])
    }

    # Validate the payment account.
    account = frappe.db.get_value(
        "Account",
        payment_account,
        ["company", "root_type", "account_type", "is_group"],
        as_dict=True
    )

    if not account:
        frappe.throw("Selected payment account does not exist.")

    if account.root_type != "Asset" or account.is_group:
        frappe.throw("Select a valid Cash or Bank ledger account.")

    if account.account_type != payment_method:
        frappe.throw(
            f"The selected account is not configured as a "
            f"{payment_method} account."
        )

    # Use the existing AgriTrace labour expense account.
    expense_account = "Farm Labour Expense - AL"

    expense = frappe.db.get_value(
        "Account",
        expense_account,
        ["company", "root_type", "is_group"],
        as_dict=True
    )

    if not expense or expense.root_type != "Expense" or expense.is_group:
        frappe.throw("Farm Labour Expense account is not configured correctly.")

    if account.company != expense.company:
        frappe.throw("Payment account and expense account must belong to the same Company.")

    # Get previously submitted payments.
    previous_payments = {
        row.task_row_name: flt(row.amount_paid)
        for row in get_assignment_payment_totals(
            assignment_name,
            for_update=True,
        )
    }
    invoiced_task_rows = get_invoiced_task_row_names(
        assignment_name,
        for_update=True,
    )

    payment_totals = {}
    task_map = {}

    for item in allocations:

        task_name = item.get("task_row_name")
        amount = flt(item.get("allocated_amount"))

        task = tasks.get(task_name)

        if not task:
            frappe.throw(f"Task {task_name} does not belong to this Assignment.")
        if task.name in invoiced_task_rows:
            frappe.throw(
                f"Task {task.name} is reserved by a Purchase Invoice and "
                "cannot be paid through the legacy Journal Entry workflow."
            )

        if task.completion_status != "Complete":
            frappe.throw("Only completed tasks can be paid.")
        if not is_legacy_per_task_work_date(task.work_date):
            frappe.throw("Only pre-retirement Per Task work can be paid.")

        if amount <= 0:
            frappe.throw("Payment amount must be greater than zero.")

        payment_totals[task_name] = (
            payment_totals.get(task_name, 0) + amount
        )

        task_map[task_name] = task

    total_payment = 0

    for task_name, amount in payment_totals.items():

        task = task_map[task_name]

        already_paid = previous_payments.get(task_name, 0)
        outstanding = flt(task.wages) - already_paid

        if amount > outstanding:
            frappe.throw(
                f"Payment exceeds outstanding wages for "
                f"{task.activity_type}. Outstanding: {outstanding}."
            )

        total_payment += amount

    # Prepare the Journal Entry.
    journal = frappe.new_doc("Journal Entry")
    journal.voucher_type = "Journal Entry"
    journal.company = expense.company
    journal.posting_date = getdate(posting_date or nowdate())
    journal.custom_farmer = assignment.farmer
    journal.custom_farm = assignment.farm
    journal.user_remark = (
        f"Farm worker payment for Assignment {assignment.name}"
    )

    # Debit labour expense.
    journal.append("accounts", {
        "account": expense_account,
        "debit_in_account_currency": total_payment
    })

    # Credit Cash or Bank.
    journal.append("accounts", {
        "account": payment_account,
        "credit_in_account_currency": total_payment
    })

    # Attach task allocation snapshots.
    for task_name, amount in payment_totals.items():

        task = task_map[task_name]

        journal.append(
            "custom_farm_worker_payment_allocations",
            {
                "farm_worker_assignment": assignment.name,
                "task_row_name": task.name,
                "farm_worker": assignment.worker,
                "activity_type": task.activity_type,
                "work_date": task.work_date,
                "quantity_worked": task.quantity_worked,
                "rate_per_task": task.rate_per_task,
                "task_wages": task.wages,
                "allocated_amount": amount
            }
        )

    journal.insert(ignore_permissions=True)
    journal.submit()

    return {
        "journal_entry": journal.name,
        "total_paid": total_payment,
        "status": "Submitted"
    }

@frappe.whitelist()
def create_worker_payment(
    assignment_name,
    allocations,
    payment_date=None,
    payment_method=None,
    payment_account=None
):
    """
    Create and submit a controlled Journal Entry
    for completed Farm Worker Assignment tasks.
    """

    user = frappe.session.user
    user_roles = frappe.get_roles(user)

    # Only Farmers and authorized AgriTrace managers
    # can use this payment workflow.
    is_manager = (
        user == "Administrator"
        or "System Manager" in user_roles
        or "AgriTrace Manager" in user_roles
    )

    is_farmer = "Farmer" in user_roles

    if not is_manager and not is_farmer:
        frappe.throw(
            "You are not authorized to make worker payments."
        )

    if not frappe.db.exists(
        "Farm Worker Assignment",
        assignment_name
    ):
        frappe.throw("Farm Worker Assignment does not exist.")

    frappe.db.sql(
        """
        SELECT name
        FROM `tabFarm Worker Assignment`
        WHERE name = %s
        FOR UPDATE
        """,
        assignment_name,
    )

    assignment = frappe.get_doc(
        "Farm Worker Assignment",
        assignment_name
    )
    validate_task_settlement_route(assignment)

    # A Farmer can only pay workers under their own account.
    if not is_manager:

        linked_farmer = frappe.db.get_value(
            "Farmer",
            {"user_account": user},
            "name"
        )

        if not linked_farmer:
            frappe.throw(
                "Your user account is not linked to a Farmer record."
            )

        if assignment.farmer != linked_farmer:
            frappe.throw(
                "You are not authorized to pay this Assignment."
            )

    if assignment.status == "Cancelled":
        frappe.throw(
            "Cannot make payments under a cancelled Assignment."
        )

    # Convert JSON received from the frontend into Python data.
    if isinstance(allocations, str):
        allocations = frappe.parse_json(allocations)

    if not isinstance(allocations, list) or not allocations:
        frappe.throw("Select at least one completed task to pay.")

    if payment_method not in ("Cash", "Bank"):
        frappe.throw("Payment Method must be Cash or Bank.")

    if not payment_account:
        frappe.throw("Select the Cash or Bank account.")

    payment_date = getdate(payment_date or nowdate())

    # Get the company's default company.
    company = frappe.defaults.get_global_default("company")

    if not company:
        frappe.throw(
            "Default Company is not configured."
        )

    # Find the existing Farm Labour Expense account.
    expense_account = frappe.db.get_value(
        "Account",
        {
            "account_name": "Farm Labour Expense",
            "company": company,
            "is_group": 0
        },
        "name"
    )

    if not expense_account:
        frappe.throw(
            "Farm Labour Expense account was not found "
            "for the default Company."
        )

    # Validate the selected payment account.
    account = frappe.db.get_value(
        "Account",
        payment_account,
        [
            "company",
            "account_type",
            "root_type",
            "is_group",
            "disabled"
        ],
        as_dict=True
    )

    if not account:
        frappe.throw("Selected payment account does not exist.")

    if account.company != company:
        frappe.throw(
            "Payment account must belong to the default Company."
        )

    if account.is_group or account.disabled:
        frappe.throw(
            "Select an active ledger account."
        )

    if account.root_type != "Asset":
        frappe.throw(
            "Payment account must be an Asset account."
        )

    if account.account_type != payment_method:
        frappe.throw(
            f"Selected account is not configured as a "
            f"{payment_method} account."
        )

    # Collect tasks belonging to this Assignment.
    tasks = {
        task.name: task
        for task in assignment.get("custom_farm_worker_task", [])
    }

    # Get amounts already paid through submitted Journal Entries.
    previous_payments = get_assignment_payment_totals(
        assignment_name,
        for_update=True,
    )

    paid_by_task = {
        row.task_row_name: flt(row.amount_paid)
        for row in previous_payments
    }
    invoiced_task_rows = get_invoiced_task_row_names(
        assignment_name,
        for_update=True,
    )

    # Validate and prepare allocations.
    new_allocations = {}
    total_amount = 0

    for item in allocations:

        task_name = item.get("task_row_name")
        amount = flt(item.get("allocated_amount"))

        if not task_name:
            frappe.throw("Every payment must reference a task.")

        task = tasks.get(task_name)

        if not task:
            frappe.throw(
                "A selected task does not belong to this Assignment."
            )
        if task.name in invoiced_task_rows:
            frappe.throw(
                f"Task {task.name} is reserved by a Purchase Invoice and "
                "cannot be paid through the legacy Journal Entry workflow."
            )

        if task.completion_status != "Complete":
            frappe.throw(
                "Only completed tasks can receive payments."
            )
        if not is_legacy_per_task_work_date(task.work_date):
            frappe.throw("Only pre-retirement Per Task work can be paid.")

        if amount <= 0:
            frappe.throw(
                "Payment amount must be greater than zero."
            )

        new_allocations[task_name] = (
            new_allocations.get(task_name, 0) + amount
        )

    # Prevent payment from exceeding outstanding wages.
    for task_name, amount in new_allocations.items():

        task = tasks[task_name]

        already_paid = paid_by_task.get(task_name, 0)
        wages = flt(task.wages)
        outstanding = max(wages - already_paid, 0)

        if amount > outstanding:
            frappe.throw(
                f"Payment exceeds the outstanding balance "
                f"for {task.activity_type}. "
                f"Outstanding balance: {outstanding}."
            )

        total_amount += amount

    if total_amount <= 0:
        frappe.throw("Payment amount must be greater than zero.")

    # Create the Journal Entry using ERPNext accounting.
    journal_entry = frappe.get_doc({
        "doctype": "Journal Entry",
        "voucher_type": (
            "Cash Entry" if payment_method == "Cash"
            else "Bank Entry"
        ),
        "company": company,
        "posting_date": payment_date,
        "user_remark": (
            f"Farm worker payment - Assignment {assignment_name}"
        ),
        "custom_farmer": assignment.farmer,
        "custom_farm": assignment.farm,
        "accounts": [
            {
                "account": expense_account,
                "debit_in_account_currency": total_amount,
                "credit_in_account_currency": 0
            },
            {
                "account": payment_account,
                "debit_in_account_currency": 0,
                "credit_in_account_currency": total_amount
            }
        ]
    })

    # Add server-generated allocation snapshots.
    for task_name, amount in new_allocations.items():

        task = tasks[task_name]

        journal_entry.append(
            "custom_farm_worker_payment_allocations",
            {
                "farm_worker_assignment": assignment_name,
                "task_row_name": task.name,
                "farm_worker": assignment.worker,
                "activity_type": task.activity_type,
                "work_date": task.work_date,
                "quantity_worked": task.quantity_worked,
                "rate_per_task": task.rate_per_task,
                "task_wages": task.wages,
                "allocated_amount": amount
            }
        )

    # These flags allow only this controlled backend workflow
    # to create the allocation-bearing Journal Entry.
    journal_entry.flags.from_agritrace_worker_payment = True
    journal_entry.flags.ignore_permissions = True

    journal_entry.insert(ignore_permissions=True)

    journal_entry.flags.from_agritrace_worker_payment = True
    journal_entry.flags.ignore_permissions = True

    journal_entry.submit()

    return {
        "status": "success",
        "payment_date": str(payment_date),
        "payment_method": payment_method,
        "total_amount": total_amount
    }

@frappe.whitelist()
def get_worker_payment_details(assignment_name, payment_method="Cash"):
    """Return completed task balances and available payment accounts."""

    user = frappe.session.user
    user_roles = frappe.get_roles(user)

    is_manager = (
        user == "Administrator"
        or "System Manager" in user_roles
        or "AgriTrace Manager" in user_roles
    )

    is_farmer = "Farmer" in user_roles

    if not is_manager and not is_farmer:
        frappe.throw(
            "You are not authorized to view worker payment details."
        )

    if not frappe.db.exists("Farm Worker Assignment", assignment_name):
        frappe.throw("Farm Worker Assignment does not exist.")

    assignment = frappe.get_doc(
        "Farm Worker Assignment",
        assignment_name
    )
    validate_task_settlement_route(assignment)

    if not is_manager:
        linked_farmer = frappe.db.get_value(
            "Farmer",
            {"user_account": user},
            "name"
        )

        if not linked_farmer or assignment.farmer != linked_farmer:
            frappe.throw(
                "You are not authorized to view this Assignment."
            )

    if payment_method not in ("Cash", "Bank"):
        frappe.throw("Invalid payment method.")

    company = frappe.defaults.get_global_default("company")

    if not company:
        frappe.throw("Default Company is not configured.")

    payment_totals = get_assignment_payment_totals(
        assignment_name
    )

    paid_by_task = {
        row.task_row_name: flt(row.amount_paid)
        for row in payment_totals
    }

    tasks = []

    for task in assignment.get("custom_farm_worker_task", []):

        if task.completion_status != "Complete":
            continue
        if not is_legacy_per_task_work_date(task.work_date):
            continue

        wages = flt(task.wages)
        amount_paid = paid_by_task.get(task.name, 0)
        outstanding = max(wages - amount_paid, 0)

        tasks.append({
            "task_row_name": task.name,
            "activity_type": task.activity_type,
            "work_date": task.work_date,
            "quantity_worked": task.quantity_worked,
            "rate_per_task": task.rate_per_task,
            "task_wages": wages,
            "amount_paid": amount_paid,
            "outstanding": outstanding
        })

    accounts = frappe.get_all(
        "Account",
        filters={
            "company": company,
            "account_type": payment_method,
            "root_type": "Asset",
            "is_group": 0,
            "disabled": 0
        },
        fields=["name", "account_name", "account_currency"],
        order_by="account_name asc"
    )

    return {
        "assignment": assignment.name,
        "worker": assignment.worker,
        "farmer": assignment.farmer,
        "farm": assignment.farm,
        "payment_method": payment_method,
        "tasks": tasks,
        "accounts": accounts
    }