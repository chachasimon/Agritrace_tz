import calendar
from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import flt, get_first_day, getdate, now_datetime, nowdate

from agritrace_tz.agritrace_tz.permission import get_linked_farmer

PER_TASK_RETIREMENT_DATE = getdate("2026-12-16")


def is_legacy_per_task_work_date(work_date):
    return bool(work_date and getdate(work_date) < PER_TASK_RETIREMENT_DATE)


def validate_farm_worker_employee_link(doc, method=None):
    get_previous = getattr(doc, "get_doc_before_save", None)
    previous = get_previous() if callable(get_previous) else None

    if doc.payment_type == "Per Task" and (
        not previous or previous.payment_type != "Per Task"
    ):
        frappe.throw(
            _(
                "Per Task is retired for new Farm Workers. Use Daily, Weekly, or Monthly payroll."
            )
        )

    if doc.payment_type == "Per Task" and doc.custom_employee:
        frappe.throw(
            "Per Task Farm Workers are non-employees and cannot be linked "
            "to an HRMS Employee. Use the Farm Worker Assignment settlement "
            "workflow for their task payments."
        )
    if doc.payment_type in {"Daily", "Weekly", "Monthly"} and not doc.custom_employee:
        frappe.throw(
            _("{0} Farm Workers must be linked to an HRMS Employee.").format(
                doc.payment_type
            )
        )

    if (
        previous
        and previous.payment_type == "Per Task"
        and doc.payment_type == "Daily"
    ):
        validate_legacy_task_settlements(doc.name)


def validate_legacy_task_settlements(worker_name):
    lock_worker_for_payroll(worker_name)
    assignments = frappe.db.sql(
        """
        SELECT name
        FROM `tabFarm Worker Assignment`
        WHERE worker = %s AND docstatus < 2
        FOR UPDATE
        """,
        (worker_name,),
        pluck=True,
    )
    if not assignments:
        return

    from agritrace_tz.agritrace_tz.farm_worker_payment import (
        get_assignment_payment_totals,
    )

    tasks = frappe.get_all(
        "Farm Worker Task",
        filters={
            "parent": ["in", assignments],
            "parenttype": "Farm Worker Assignment",
            "parentfield": "custom_farm_worker_task",
            "completion_status": "Complete",
        },
        fields=["name", "parent", "wages"],
    )

    for assignment_name in assignments:
        paid_by_task = {
            row.task_row_name: flt(row.amount_paid)
            for row in get_assignment_payment_totals(assignment_name)
        }
        draft_invoice = frappe.db.sql(
            """
            SELECT invoice.name
            FROM `tabPurchase Invoice Item` item
            INNER JOIN `tabPurchase Invoice` invoice
                ON invoice.name = item.parent
            WHERE
                item.custom_farm_worker_assignment = %s
                AND item.custom_farm_worker_task_row IS NOT NULL
                AND invoice.docstatus = 0
            LIMIT 1
            """,
            (assignment_name,),
            as_dict=True,
        )
        if draft_invoice:
            frappe.throw(
                _(
                    "Resolve draft task invoice {0} before changing this worker from Per Task to Daily."
                ).format(draft_invoice[0].name)
            )

        for task in tasks:
            if task.parent != assignment_name:
                continue

            amount_due = max(flt(task.wages) - paid_by_task.get(task.name, 0), 0)
            if amount_due > 0.005:
                frappe.throw(
                    _(
                        "Complete the existing Per Task settlement for Assignment {0}, task {1}, before changing this worker to Daily."
                    ).format(assignment_name, task.name)
                )


def validate_employee_payroll_route(doc, method=None):
    if not doc.employee:
        return

    worker = frappe.db.get_value(
        "Farm Worker",
        {"custom_employee": doc.employee},
        ["name", "payment_type"],
        as_dict=True,
    )

    if worker and worker.payment_type == "Per Task":
        frappe.throw(
            f"Employee {doc.employee} is linked to Per Task Farm Worker "
            f"{worker.name}. Per-task earnings must use the Farm Worker "
            "Assignment settlement workflow, not HRMS payroll."
        )

    if worker and worker.payment_type in {"Weekly", "Monthly", "Daily"}:
        if doc.doctype == "Salary Structure Assignment":
            validate_fixed_salary_structure(worker, doc.salary_structure)
            if worker.payment_type == "Daily" and flt(doc.base) <= 0:
                frappe.throw(
                    _("Daily Salary Structure Assignment must have a positive rate.")
                )

        if (
            doc.doctype == "Salary Slip"
            and doc.payroll_frequency
            and doc.payroll_frequency != worker.payment_type
        ):
            frappe.throw(
                _(
                    "Salary Slip frequency must be {0} for fixed-wage Farm Worker {1}."
                ).format(worker.payment_type, worker.name)
            )
        if (
            doc.doctype == "Salary Slip"
            and doc.salary_structure
            and worker.payment_type != "Daily"
        ):
            validate_fixed_salary_structure(worker, doc.salary_structure)

    if worker and doc.doctype == "Salary Slip":
        validate_no_overlapping_salary_slip(doc, worker)

        if worker.payment_type == "Daily":
            validate_daily_worker_salary_slip(doc, worker)

        start_month = get_first_day(getdate(doc.start_date))
        end_month = get_first_day(getdate(doc.end_date))
        existing_invoice = frappe.db.get_value(
            "Purchase Invoice",
            {
                "custom_farm_worker": worker.name,
                "custom_salary_month": ["between", [start_month, end_month]],
                "docstatus": ["in", [0, 1, 2]],
            },
            "name",
        )

        if existing_invoice:
            frappe.throw(
                f"Salary Slip cannot be created for {worker.name}: "
                f"monthly Supplier Purchase Invoice {existing_invoice} "
                "already exists for an overlapping payroll month."
            )


def validate_fixed_salary_structure(worker, salary_structure_name):
    structure = frappe.get_doc("Salary Structure", salary_structure_name)
    if structure.payroll_frequency != worker.payment_type:
        frappe.throw(
            _(
                "Salary Structure frequency must be {0} for fixed-wage Farm Worker {1}."
            ).format(worker.payment_type, worker.name)
        )

    if worker.payment_type == "Daily":
        prorated_earnings = [
            row.salary_component
            for row in structure.earnings
            if row.depends_on_payment_days
        ]
        if not structure.earnings:
            frappe.throw(_("Daily Salary Structure must have at least one earning component."))
        if prorated_earnings:
            frappe.throw(
                _(
                    "Daily Salary Structure earnings must use the assigned daily rate without payment-day proration; payroll is gated by Farmer-approved work for each exact date. Update these components: {0}."
                ).format(", ".join(prorated_earnings))
            )
        return

    prorated_earnings = [
        row.salary_component
        for row in structure.earnings
        if row.depends_on_payment_days
    ]
    if prorated_earnings:
        frappe.throw(
            _(
                "Fixed wages must not be prorated by attendance. Disable Depends on Payment Days for these Salary Structure earning components: {0}."
            ).format(", ".join(prorated_earnings))
        )


def set_fixed_worker_salary_slip_period(doc, method=None):
    if not doc.employee:
        return

    worker = frappe.db.get_value(
        "Farm Worker",
        {"custom_employee": doc.employee},
        ["name", "payment_type"],
        as_dict=True,
    )
    if not worker or worker.payment_type not in {"Weekly", "Monthly", "Daily"}:
        return

    if doc.payroll_frequency and doc.payroll_frequency != worker.payment_type:
        frappe.throw(
            _(
                "Salary Slip frequency must be {0} for fixed-wage Farm Worker {1}."
            ).format(worker.payment_type, worker.name)
        )
    doc.payroll_frequency = worker.payment_type

    if worker.payment_type == "Daily":
        if doc.start_date and doc.end_date:
            if getdate(doc.start_date) != getdate(doc.end_date):
                frappe.throw(_("Daily payroll periods must cover exactly one date."))
            work_date = getdate(doc.start_date)
        elif doc.start_date:
            work_date = getdate(doc.start_date)
        elif doc.end_date:
            work_date = getdate(doc.end_date)
        else:
            work_date = getdate(doc.posting_date or nowdate())

        doc.start_date = work_date
        doc.end_date = work_date
        return

    if worker.payment_type == "Monthly":
        if doc.start_date and doc.end_date:
            start = getdate(doc.start_date)
            end = getdate(doc.end_date)
            month_end = start.replace(
                day=calendar.monthrange(start.year, start.month)[1]
            )
            if start.day != 1 or end != month_end:
                frappe.throw(
                    _(
                        "Monthly payroll periods must cover one complete calendar month."
                    )
                )
        return

    if doc.start_date:
        start = getdate(doc.start_date)
        if start.isoweekday() != 1:
            frappe.throw(_("Weekly payroll periods must start on Monday."))
        end = start + timedelta(days=6)
        if doc.end_date and getdate(doc.end_date) != end:
            frappe.throw(_("Weekly payroll periods must run Monday through Sunday."))
    elif doc.end_date:
        end = getdate(doc.end_date)
        if end.isoweekday() != 7:
            frappe.throw(_("Weekly payroll periods must end on Sunday."))
        start = end - timedelta(days=6)
    else:
        posting_date = getdate(doc.posting_date)
        start = posting_date - timedelta(days=posting_date.weekday())
        end = start + timedelta(days=6)

    doc.start_date = start
    doc.end_date = end


def validate_fixed_worker_invoice_route(worker):
    if worker.custom_employee:
        worker_name = worker.get("name") or worker.get("worker_name") or _("Unknown")
        frappe.throw(
            f"Farm Worker {worker_name} is linked to HRMS Employee "
            f"{worker.custom_employee}. Pay this worker through HRMS payroll, "
            "not a Supplier Purchase Invoice."
        )


def validate_task_settlement_route(assignment):
    payment_type = frappe.db.get_value(
        "Farm Worker",
        assignment.worker,
        "payment_type",
    )
    if payment_type != "Per Task":
        frappe.throw(
            "Farm Worker Assignment settlement is only for Per Task workers. "
            "Fixed-wage workers must be paid through HRMS payroll."
        )
    assignment_creation = frappe.db.get_value(
        "Farm Worker Assignment", assignment.name, "creation"
    )
    if (
        not assignment_creation
        or getdate(assignment_creation) >= PER_TASK_RETIREMENT_DATE
    ):
        frappe.throw(
            _("Per Task settlement is available only for legacy Assignments created before {0}.").format(
                PER_TASK_RETIREMENT_DATE
            )
        )


def validate_daily_worker_salary_slip(doc, worker):
    work_date = getdate(doc.start_date)
    if getdate(doc.end_date) != work_date:
        frappe.throw(_("Daily Salary Slips must cover exactly one date."))

    if doc.salary_structure:
        validate_fixed_salary_structure(worker, doc.salary_structure)

    approved_task = frappe.db.sql(
        """
        SELECT task.name, task.attendance
        FROM `tabFarm Worker Assignment` assignment
        INNER JOIN `tabFarm Worker Task` task
            ON task.parent = assignment.name
        WHERE
            assignment.worker = %s
            AND assignment.docstatus < 2
            AND task.parenttype = 'Farm Worker Assignment'
            AND task.parentfield = 'custom_farm_worker_task'
            AND task.work_date = %s
            AND task.completion_status = 'Complete'
            AND task.farmer_approved = 1
        LIMIT 1
        """,
        (worker.name, work_date),
        as_dict=True,
    )
    if not approved_task:
        frappe.throw(
            _(
                "Daily payroll for {0} on {1} requires at least one completed task approved by the Farmer."
            ).format(worker.worker_name or worker.name, work_date)
        )

    validate_no_legacy_task_settlement(worker.name, work_date)

    attendance = frappe.db.get_value(
        "Attendance",
        approved_task[0].attendance,
        ["status", "docstatus", "employee", "attendance_date"],
        as_dict=True,
    )
    if (
        not attendance
        or attendance.status != "Present"
        or attendance.docstatus != 1
        or attendance.employee != doc.employee
        or getdate(attendance.attendance_date) != work_date
    ):
        frappe.throw(
            _("The approved work date must have a submitted Present Attendance record.")
        )


def validate_no_overlapping_salary_slip(doc, worker):
    if worker.payment_type not in {"Daily", "Weekly", "Monthly"}:
        return

    lock_worker_for_payroll(worker.name)
    existing_slip = frappe.db.sql(
        """
        SELECT name
        FROM `tabSalary Slip`
        WHERE
            employee = %s
            AND start_date <= %s
            AND end_date >= %s
            AND docstatus < 2
            AND name != %s
        LIMIT 1
        FOR UPDATE
        """,
        (
            doc.employee,
            getdate(doc.end_date),
            getdate(doc.start_date),
            doc.name or "",
        ),
        as_dict=True,
    )
    if existing_slip:
        frappe.throw(
            _(
                "Salary Slip {0} already overlaps the payroll period for Employee {1}."
            ).format(
                existing_slip[0].name, doc.employee
            )
        )


def validate_no_legacy_task_settlement(worker_name, work_date):
    invoiced_task = frappe.db.sql(
        """
        SELECT invoice.name
        FROM `tabFarm Worker Assignment` assignment
        INNER JOIN `tabFarm Worker Task` task
            ON task.parent = assignment.name
        INNER JOIN `tabPurchase Invoice Item` item
            ON item.custom_farm_worker_assignment = assignment.name
            AND item.custom_farm_worker_task_row = task.name
        INNER JOIN `tabPurchase Invoice` invoice
            ON invoice.name = item.parent
        WHERE
            assignment.worker = %s
            AND task.work_date = %s
            AND invoice.docstatus IN (0, 1)
        LIMIT 1
        """,
        (worker_name, work_date),
        as_dict=True,
    )
    if invoiced_task:
        frappe.throw(
            _(
                "Daily payroll cannot include {0}: a task Purchase Invoice ({1}) already exists for this work date. Resolve that legacy invoice first."
            ).format(work_date, invoiced_task[0].name)
        )

    journal_payment = frappe.db.sql(
        """
        SELECT journal.name
        FROM `tabFarm Worker Assignment` assignment
        INNER JOIN `tabFarm Worker Task` task
            ON task.parent = assignment.name
        INNER JOIN `tabFarm Worker Payment Allocation` allocation
            ON allocation.farm_worker_assignment = assignment.name
            AND allocation.task_row_name = task.name
        INNER JOIN `tabJournal Entry` journal
            ON journal.name = allocation.parent
        WHERE
            assignment.worker = %s
            AND task.work_date = %s
            AND allocation.parenttype = 'Journal Entry'
            AND allocation.parentfield = 'custom_farm_worker_payment_allocations'
            AND journal.docstatus = 1
        LIMIT 1
        """,
        (worker_name, work_date),
        as_dict=True,
    )
    if journal_payment:
        frappe.throw(
            _(
                "Daily payroll cannot include {0}: task payment Journal Entry {1} already exists for this work date."
            ).format(work_date, journal_payment[0].name)
        )


@frappe.whitelist(methods=["POST"])
def approve_daily_work_date(assignment_name, work_date):
    work_date = getdate(work_date)
    assignment = frappe.get_doc("Farm Worker Assignment", assignment_name)

    linked_farmer = get_linked_farmer(frappe.session.user)
    if (
        "Farmer" not in frappe.get_roles(frappe.session.user)
        or not linked_farmer
        or linked_farmer != assignment.farmer
    ):
        frappe.throw(
            _("Only the Farmer assigned to this work can approve it."),
            frappe.PermissionError,
        )

    if assignment.status != "Active":
        frappe.throw(_("Only work in an Active Assignment can be approved."))

    worker = frappe.get_doc("Farm Worker", assignment.worker)
    if worker.payment_type != "Daily" or not worker.custom_employee:
        frappe.throw(
            _("Daily approval is only available for Daily workers linked to an Employee.")
        )

    lock_worker_for_payroll(worker.name)

    if not assignment.start_date or work_date < getdate(assignment.start_date):
        frappe.throw(_("Work Date must fall within this Assignment."))
    if assignment.end_date and work_date > getdate(assignment.end_date):
        frappe.throw(_("Work Date must fall within this Assignment."))
    if work_date > getdate(nowdate()):
        frappe.throw(_("Future work cannot be approved."))

    tasks = [
        task
        for task in assignment.get("custom_farm_worker_task") or []
        if task.work_date
        and getdate(task.work_date) == work_date
        and task.completion_status == "Complete"
    ]
    if not tasks:
        frappe.throw(
            _("There are no completed tasks for this Assignment on {0}.").format(
                work_date
            )
        )

    validate_no_legacy_task_settlement(assignment.worker, work_date)

    if frappe.db.sql(
        """
        SELECT task.name
        FROM `tabFarm Worker Assignment` assignment
        INNER JOIN `tabFarm Worker Task` task
            ON task.parent = assignment.name
        WHERE
            assignment.worker = %s
            AND assignment.docstatus < 2
            AND task.parenttype = 'Farm Worker Assignment'
            AND task.parentfield = 'custom_farm_worker_task'
            AND task.work_date = %s
            AND task.farmer_approved = 1
        LIMIT 1
        FOR UPDATE
        """,
        (assignment.worker, work_date),
    ):
        frappe.throw(
            _("This worker already has Farmer-approved work for {0}.").format(
                work_date
            )
        )

    salary_assignment = frappe.db.get_value(
        "Salary Structure Assignment",
        {
            "employee": worker.custom_employee,
            "docstatus": 1,
            "from_date": ["<=", work_date],
        },
        ["name", "salary_structure", "base", "from_date"],
        as_dict=True,
        order_by="from_date desc",
    )
    if (
        not salary_assignment
        or flt(salary_assignment.base) <= 0
    ):
        frappe.throw(
            _(
                "A submitted Daily Salary Structure Assignment with a positive rate is required for {0}."
            ).format(worker.custom_employee)
        )
    structure = frappe.get_doc("Salary Structure", salary_assignment.salary_structure)
    if structure.payroll_frequency != "Daily":
        frappe.throw(_("The linked Salary Structure must use Daily payroll frequency."))
    validate_fixed_salary_structure(worker, salary_assignment.salary_structure)

    existing_attendance = frappe.db.sql(
        """
        SELECT name, status, docstatus
        FROM `tabAttendance`
        WHERE
            employee = %s
            AND attendance_date = %s
            AND docstatus < 2
        LIMIT 1
        FOR UPDATE
        """,
        (worker.custom_employee, work_date),
        as_dict=True,
    )
    existing_attendance = existing_attendance[0] if existing_attendance else None
    if existing_attendance and existing_attendance.status != "Present":
        frappe.throw(
            _("Attendance {0} is {1}. Resolve it before approving work for this date.").format(
                existing_attendance.name, existing_attendance.status
            )
        )
    if existing_attendance and existing_attendance.docstatus == 0:
        attendance_doc = frappe.get_doc("Attendance", existing_attendance.name)
        attendance_doc.flags.ignore_permissions = True
        attendance_doc.submit()
    elif existing_attendance:
        attendance_name = existing_attendance.name
    else:
        attendance_doc = frappe.get_doc(
            {
                "doctype": "Attendance",
                "employee": worker.custom_employee,
                "attendance_date": work_date,
                "status": "Present",
            }
        )
        attendance_doc.flags.ignore_permissions = True
        attendance_doc.insert()
        attendance_doc.submit()

    attendance_name = (
        existing_attendance.name if existing_attendance else attendance_doc.name
    )

    frappe.flags.approving_daily_work_assignment = assignment.name
    try:
        for task in tasks:
            task.farmer_approved = 1
            task.farmer_approved_by = frappe.session.user
            task.farmer_approved_on = now_datetime()
            task.attendance = attendance_name
        assignment.save()
    finally:
        frappe.flags.approving_daily_work_assignment = None

    return {"attendance": attendance_name, "approved_tasks": len(tasks)}


def lock_worker_for_payroll(worker_name):
    frappe.db.sql(
        "SELECT name FROM `tabFarm Worker` WHERE name = %s FOR UPDATE",
        (worker_name,),
    )
