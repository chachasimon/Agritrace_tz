import frappe
from frappe.utils import flt, getdate, nowdate


def get_assignment_payment_totals(assignment_name):
    """Return submitted payment totals grouped by task row."""

    return frappe.db.sql(
        """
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
        """,
        (assignment_name,),
        as_dict=True
    )


def recalculate_assignment_task_payments(assignment_name):
    """Recalculate task payment balances from submitted allocations."""

    if not frappe.db.exists(
        "Farm Worker Assignment",
        assignment_name
    ):
        frappe.throw("Farm Worker Assignment does not exist.")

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

def validate_worker_payment_journal_entry(doc, method=None):
    """Validate AgriTrace worker-payment allocations."""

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
    previous_payments = frappe.db.sql(
        """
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
        """,
        (assignment_name,),
        as_dict=True
    )

    paid_by_task = {
        row.task_row_name: flt(row.amount_paid)
        for row in previous_payments
    }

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

        if task.completion_status != "Complete":
            frappe.throw(
                "Only completed tasks can receive payments."
            )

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
        for row in get_assignment_payment_totals(assignment_name)
    }

    payment_totals = {}
    task_map = {}

    for item in allocations:

        task_name = item.get("task_row_name")
        amount = flt(item.get("allocated_amount"))

        task = tasks.get(task_name)

        if not task:
            frappe.throw(f"Task {task_name} does not belong to this Assignment.")

        if task.completion_status != "Complete":
            frappe.throw("Only completed tasks can be paid.")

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

    assignment = frappe.get_doc(
        "Farm Worker Assignment",
        assignment_name
    )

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
        assignment_name
    )

    paid_by_task = {
        row.task_row_name: flt(row.amount_paid)
        for row in previous_payments
    }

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

        if task.completion_status != "Complete":
            frappe.throw(
                "Only completed tasks can receive payments."
            )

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