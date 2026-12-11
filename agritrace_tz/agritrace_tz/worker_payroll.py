import calendar
from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import get_first_day, getdate


def validate_farm_worker_employee_link(doc, method=None):
    if doc.payment_type == "Per Task" and doc.custom_employee:
        frappe.throw(
            "Per Task Farm Workers are non-employees and cannot be linked "
            "to an HRMS Employee. Use the Farm Worker Assignment settlement "
            "workflow for their task payments."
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

    if worker and worker.payment_type in {"Weekly", "Monthly"}:
        if doc.doctype == "Salary Structure Assignment":
            validate_fixed_salary_structure(worker, doc.salary_structure)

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
        if doc.doctype == "Salary Slip" and doc.salary_structure:
            validate_fixed_salary_structure(worker, doc.salary_structure)

    if worker and doc.doctype == "Salary Slip":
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
    if not worker or worker.payment_type not in {"Weekly", "Monthly"}:
        return

    if doc.payroll_frequency and doc.payroll_frequency != worker.payment_type:
        frappe.throw(
            _(
                "Salary Slip frequency must be {0} for fixed-wage Farm Worker {1}."
            ).format(worker.payment_type, worker.name)
        )
    doc.payroll_frequency = worker.payment_type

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
        frappe.throw(
            f"Farm Worker {worker.name} is linked to HRMS Employee "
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
