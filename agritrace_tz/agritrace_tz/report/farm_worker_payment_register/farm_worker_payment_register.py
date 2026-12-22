# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import calendar

import frappe
from frappe import _
from frappe.utils import flt, getdate

from agritrace_tz.agritrace_tz.worker_payroll import (
    PER_TASK_RETIREMENT_DATE,
)
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters=None, payroll_only=False):
    filters = frappe._dict(filters or {})
    restrict_manager_farm(filters)
    if filters.get("from_date") and filters.get("to_date"):
        if getdate(filters.from_date) > getdate(filters.to_date):
            frappe.throw(_("From Date cannot be after To Date."))
    farmer_scope = get_farmer_scope(filters)
    if payroll_only and filters.get("payment_type") not in (None, "", "Daily", "Weekly", "Monthly"):
        frappe.throw(_("Select Daily, Weekly, or Monthly payroll."))
    rows = get_data(filters, farmer_scope, payroll_only=payroll_only)
    for row in rows:
        row["currency_label"] = row.get("currency") or _("Unknown")

    counted_rows = [row for row in rows if row.get("amount_owed") is not None]
    has_unknown_currency = any(not row.get("currency") for row in counted_rows)
    report_summary = []
    has_unknown_payments = False
    for currency in sorted({row["currency"] for row in counted_rows if row.get("currency")}):
        group = [row for row in counted_rows if row.get("currency") == currency]
        unknown = any(row.get("amount_paid") is None or row.get("outstanding") is None for row in group)
        has_unknown_payments |= unknown
        totals = (
            (_("Gross Labour Cost"), sum(flt(row.get("gross_amount")) for row in group), "Blue"),
            (_("Payroll Deductions"), sum(flt(row.get("deductions")) for row in group), "Orange"),
            (_("Total Owed"), sum(flt(row.get("amount_owed")) for row in group), "Blue"),
            (_("Known Paid (Incomplete)") if unknown else _("Total Paid"), sum(flt(row.get("amount_paid")) for row in group), "Green"),
            (_("Known Outstanding (Incomplete)") if unknown else _("Outstanding"), sum(flt(row.get("outstanding")) for row in group), "Orange"),
        )
        report_summary.extend({
            "label": f"{label} ({currency}{', ' + _('known currency only') if has_unknown_currency else ''})",
            "value": value,
            "datatype": "Currency",
            "currency": currency,
            "indicator": indicator,
        } for label, value, indicator in totals)

    message = _(
        "Salary Slip Farm reflects the worker's current Farm, not necessarily the "
        "historical work location. Salary periods overlapping the date range are "
        "included in full. Totals are separated by source Company currency."
    )
    if has_unknown_payments:
        message += " " + _(
            "Some worker payments cannot be attributed to individual records. "
            "Their paid and outstanding amounts are unknown and excluded from the "
            "incomplete paid and outstanding totals."
        )
    if has_unknown_currency and not payroll_only:
        message += " " + _(
            "Rows with unknown currency, including legacy task wages, are excluded "
            "from currency totals; their payment and outstanding amounts may be unknown."
        )
    return get_columns(), rows, message, None, report_summary


def get_columns():
    return [
        {
            "label": _("Worker"),
            "fieldname": "worker",
            "fieldtype": "Link",
            "options": "Farm Worker",
            "width": 150,
        },
        {
            "label": _("Worker Name"),
            "fieldname": "worker_name",
            "fieldtype": "Data",
            "width": 150,
        },
        {
            "label": _("Payment Type"),
            "fieldname": "payment_type",
            "fieldtype": "Data",
            "width": 110,
        },
        {
            "label": _("Farmer"),
            "fieldname": "farmer",
            "fieldtype": "Link",
            "options": "Farmer",
            "width": 140,
        },
        {
            "label": _("Farm"),
            "fieldname": "farm",
            "fieldtype": "Link",
            "options": "Farm",
            "width": 150,
        },
        {
            "label": _("Period Start"),
            "fieldname": "period_start",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": _("Period End"),
            "fieldname": "period_end",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": _("Work Date"),
            "fieldname": "work_date",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": _("Task / Activity"),
            "fieldname": "activity",
            "fieldtype": "Data",
            "width": 160,
        },
        {
            "label": _("Quantity"),
            "fieldname": "quantity",
            "fieldtype": "Float",
            "width": 90,
        },
        {
            "label": _("Record Type"),
            "fieldname": "record_type",
            "fieldtype": "Data",
            "width": 145,
        },
        {
            "label": _("Source Record"),
            "fieldname": "source_record",
            "fieldtype": "Dynamic Link",
            "options": "source_doctype",
            "width": 170,
        },
        {
            "label": _("Invoice"),
            "fieldname": "purchase_invoice",
            "fieldtype": "Link",
            "options": "Purchase Invoice",
            "width": 160,
        },
        {
            "label": _("Task Row"),
            "fieldname": "task_row",
            "fieldtype": "Data",
            "width": 110,
        },
        {
            "label": _("Company"),
            "fieldname": "source_company",
            "fieldtype": "Link",
            "options": "Company",
            "width": 140,
        },
        {
            "label": _("Amount Currency"),
            "fieldname": "currency_label",
            "fieldtype": "Data",
            "width": 120,
        },
        {
            "label": _("Gross Amount"),
            "fieldname": "gross_amount",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 125,
        },
        {
            "label": _("Deductions"),
            "fieldname": "deductions",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 115,
        },
        {
            "label": _("Payroll Adjustment"),
            "fieldname": "payroll_adjustment",
            "fieldtype": "Link",
            "options": "Farm Worker Payroll Adjustment",
            "width": 180,
        },
        {
            "label": _("Adjustment Reason"),
            "fieldname": "adjustment_reason",
            "fieldtype": "Data",
            "width": 220,
        },
        {
            "label": _("Amount Owed"),
            "fieldname": "amount_owed",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 125,
        },
        {
            "label": _("Amount Paid"),
            "fieldname": "amount_paid",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 125,
        },
        {
            "label": _("Outstanding"),
            "fieldname": "outstanding",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 125,
        },
        {
            "label": _("Working Days"),
            "fieldname": "working_days",
            "fieldtype": "Float",
            "width": 100,
        },
        {
            "label": _("Payment Days"),
            "fieldname": "payment_days",
            "fieldtype": "Float",
            "width": 100,
        },
        {
            "label": _("Absent Days"),
            "fieldname": "absent_days",
            "fieldtype": "Float",
            "width": 95,
        },
        {
            "label": _("Leave Without Pay"),
            "fieldname": "leave_without_pay",
            "fieldtype": "Float",
            "width": 125,
        },
        {
            "label": _("Invoice Status"),
            "fieldname": "invoice_status",
            "fieldtype": "Data",
            "width": 110,
        },
        {
            "label": _("Settlement Status"),
            "fieldname": "settlement_status",
            "fieldtype": "Data",
            "width": 185,
        },
        {
            "label": _("Payment References"),
            "fieldname": "payment_references",
            "fieldtype": "Data",
            "width": 190,
        },
    ]


def get_farmer_scope(filters):
    user = frappe.session.user
    roles = set(frappe.get_roles(user))
    if user == "Administrator" or roles.intersection(
        {"System Manager", "AgriTrace Manager"}
    ):
        return filters.get("farmer")

    if "Farmer" not in roles:
        frappe.throw(_("You are not authorized to view the Farm Worker Payment Register."))

    farmer = frappe.db.get_value("Farmer", {"user_account": user}, "name")
    if not farmer:
        frappe.throw(_("Your user account is not linked to a Farmer record."))
    if filters.get("farmer") and filters.farmer != farmer:
        frappe.throw(_("You can only view your own Farm Worker payment records."))
    return farmer


def get_data(filters, farmer_scope=None, payroll_only=False):
    rows = []
    if not payroll_only:
        task_rows = get_task_rows(filters, farmer_scope)
        if task_rows:
            rows.extend(add_task_payment_details(task_rows))

    salary_rows = get_salary_slip_rows(filters, farmer_scope)
    if salary_rows:
        rows.extend(add_salary_payment_details(salary_rows))

    if not payroll_only:
        monthly_invoice_rows = get_monthly_invoice_rows(filters, farmer_scope)
        if monthly_invoice_rows:
            rows.extend(
                add_monthly_invoice_details(monthly_invoice_rows, salary_rows)
            )

    if filters.get("status"):
        rows = [
            row
            for row in rows
            if row["settlement_status"] == filters.status
        ]

    rows.sort(
        key=lambda row: (
            row.get("period_start") or row.get("work_date") or "",
            row.get("worker_name") or "",
            row.get("record_type") or "",
        ),
        reverse=True,
    )
    return rows


def get_task_rows(filters, farmer_scope):
    if filters.get("payment_type") and filters.payment_type not in {
        "Per Task",
        "Daily",
    }:
        return []

    has_legacy_task_settlement = """
        (
            EXISTS (
                SELECT 1
                FROM `tabPurchase Invoice Item` item
                INNER JOIN `tabPurchase Invoice` invoice
                    ON invoice.name = item.parent
                WHERE
                    item.custom_farm_worker_assignment = assignment.name
                    AND item.custom_farm_worker_task_row = task.name
                    AND invoice.docstatus IN (0, 1)
            )
            OR EXISTS (
                SELECT 1
                FROM `tabFarm Worker Payment Allocation` allocation
                INNER JOIN `tabJournal Entry` journal
                    ON journal.name = allocation.parent
                WHERE
                    allocation.farm_worker_assignment = assignment.name
                    AND allocation.task_row_name = task.name
                    AND allocation.parenttype = 'Journal Entry'
                    AND allocation.parentfield = 'custom_farm_worker_payment_allocations'
                    AND journal.docstatus = 1
            )
        )
    """
    conditions = [
        "assignment.docstatus < 2",
        "task.parenttype = 'Farm Worker Assignment'",
        "task.parentfield = 'custom_farm_worker_task'",
        "task.completion_status = 'Complete'",
    ]
    values = []

    if filters.get("payment_type") == "Per Task":
        conditions.append("worker.payment_type = 'Per Task'")
        conditions.append("task.work_date < %s")
        values.append(PER_TASK_RETIREMENT_DATE)
    elif filters.get("payment_type") == "Daily":
        conditions.extend(
            [
                "worker.payment_type = 'Daily'",
                has_legacy_task_settlement,
                "task.work_date < %s",
            ]
        )
        values.append(PER_TASK_RETIREMENT_DATE)
    else:
        conditions.append(
            f"((worker.payment_type = 'Per Task' AND task.work_date < %s) OR "
            f"(worker.payment_type = 'Daily' AND task.work_date < %s "
            f"AND {has_legacy_task_settlement}))"
        )
        values.extend([PER_TASK_RETIREMENT_DATE, PER_TASK_RETIREMENT_DATE])

    add_filter(conditions, values, "assignment.farmer", farmer_scope)
    add_filter(conditions, values, "assignment.farmer", filters.get("farmer"))
    add_filter(conditions, values, "assignment.farm", filters.get("farm"))
    add_filter(conditions, values, "assignment.worker", filters.get("worker"))
    if filters.get("from_date"):
        conditions.append("task.work_date >= %s")
        values.append(filters.from_date)
    if filters.get("to_date"):
        conditions.append("task.work_date <= %s")
        values.append(filters.to_date)

    return frappe.db.sql(
        f"""
        SELECT
            assignment.name AS assignment,
            assignment.farmer,
            assignment.farm,
            assignment.worker,
            worker.worker_name,
            worker.payment_type,
            task.name AS task_row,
            task.work_date,
            task.activity_type AS activity,
            task.quantity_worked AS quantity,
            task.wages AS gross_amount
        FROM `tabFarm Worker Assignment` assignment
        INNER JOIN `tabFarm Worker Task` task
            ON task.parent = assignment.name
        INNER JOIN `tabFarm Worker` worker
            ON worker.name = assignment.worker
        WHERE {' AND '.join(conditions)}
        ORDER BY task.work_date DESC, worker.worker_name
        """,
        tuple(values),
        as_dict=True,
    )


def add_task_payment_details(task_rows):
    assignment_names = list({row.assignment for row in task_rows})
    placeholders = ", ".join(["%s"] * len(assignment_names))

    journal_rows = frappe.db.sql(
        f"""
        SELECT
            allocation.farm_worker_assignment AS assignment,
            allocation.task_row_name AS task_row,
            GROUP_CONCAT(DISTINCT journal.name ORDER BY journal.name) AS payment_refs
        FROM `tabFarm Worker Payment Allocation` allocation
        INNER JOIN `tabJournal Entry` journal
            ON journal.name = allocation.parent
        WHERE
            allocation.parenttype = 'Journal Entry'
            AND allocation.parentfield = 'custom_farm_worker_payment_allocations'
            AND allocation.farm_worker_assignment IN ({placeholders})
            AND journal.docstatus = 1
        GROUP BY allocation.farm_worker_assignment, allocation.task_row_name
        """,
        tuple(assignment_names),
        as_dict=True,
    )
    paid_by_task = {
        (row.assignment, row.task_row): {
            "references": row.payment_refs or "",
        }
        for row in journal_rows
    }

    invoice_rows = frappe.db.sql(
        f"""
        SELECT DISTINCT
            item.custom_farm_worker_assignment AS assignment,
            item.custom_farm_worker_task_row AS task_row,
            invoice.name AS invoice,
            invoice.docstatus
        FROM `tabPurchase Invoice Item` item
        INNER JOIN `tabPurchase Invoice` invoice
            ON invoice.name = item.parent
        WHERE
            item.parenttype = 'Purchase Invoice'
            AND item.parentfield = 'items'
            AND item.custom_farm_worker_assignment IN ({placeholders})
            AND item.custom_farm_worker_task_row IS NOT NULL
            AND invoice.docstatus IN (0, 1)
        """,
        tuple(assignment_names),
        as_dict=True,
    )
    invoices_by_task = {}
    invoice_names = set()
    for row in invoice_rows:
        key = (row.assignment, row.task_row)
        invoices_by_task.setdefault(key, []).append(row)
        invoice_names.add(row.invoice)

    payment_references = get_invoice_payment_references(invoice_names)
    rows = []

    for task in task_rows:
        key = (task.assignment, task.task_row)
        legacy = paid_by_task.get(key, {})
        invoice_records = invoices_by_task.get(key, [])
        invoice_statuses = []
        invoice_names_for_task = []
        invoice_payment_refs = set()

        for invoice in invoice_records:
            invoice_names_for_task.append(invoice.invoice)
            if invoice.docstatus == 0:
                invoice_statuses.append(_("Draft"))
                continue

            invoice_statuses.append(_("Submitted"))
            invoice_payment_refs.update(
                payment_references.get(invoice.invoice, [])
            )

        owed = flt(task.gross_amount)
        paid = None
        balance = None
        status = _("Currency unverified")

        rows.append({
            "worker": task.worker,
            "worker_name": task.worker_name,
            "payment_type": _("Per Task (Legacy)"),
            "farmer": task.farmer,
            "farm": task.farm,
            "work_date": task.work_date,
            "period_start": task.work_date,
            "period_end": task.work_date,
            "activity": task.activity,
            "quantity": task.quantity,
            "record_type": _("Legacy Per Task Settlement"),
            "source_doctype": "Farm Worker Assignment",
            "source_record": task.assignment,
            "purchase_invoice": ", ".join(sorted(set(invoice_names_for_task))),
            "task_row": task.task_row,
            "currency": None,
            "gross_amount": owed,
            "deductions": 0,
            "amount_owed": owed,
            "amount_paid": paid,
            "outstanding": balance,
            "invoice_status": ", ".join(sorted(set(invoice_statuses))) or _("No Invoice"),
            "settlement_status": status,
            "payment_references": ", ".join(
                sorted(
                    set(filter(None, legacy.get("references", "").split(",")))
                    | invoice_payment_refs
                )
            ),
        })

    return rows


def get_salary_slip_rows(filters, farmer_scope):
    if filters.get("payment_type") == "Per Task":
        return []

    conditions = [
        "salary_slip.docstatus = 1",
        "salary_slip.status IN ('Submitted', 'Withheld')",
        "salary_slip.payroll_frequency IN ('Daily', 'Weekly', 'Monthly')",
    ]
    values = []
    add_filter(conditions, values, "worker.farmer", farmer_scope)
    add_filter(conditions, values, "worker.farmer", filters.get("farmer"))
    add_filter(conditions, values, "worker.custom_farm", filters.get("farm"))
    add_filter(conditions, values, "worker.name", filters.get("worker"))
    add_filter(conditions, values, "salary_slip.payroll_frequency", filters.get("payment_type"))
    add_filter(conditions, values, "salary_slip.company", filters.get("company"))
    if filters.get("from_date"):
        conditions.append("salary_slip.end_date >= %s")
        values.append(filters.from_date)
    if filters.get("to_date"):
        conditions.append("salary_slip.start_date <= %s")
        values.append(filters.to_date)

    return frappe.db.sql(
        f"""
        SELECT
            salary_slip.name AS salary_slip,
            salary_slip.payroll_entry,
            salary_slip.employee,
            salary_slip.employee_name,
            salary_slip.start_date,
            salary_slip.end_date,
            salary_slip.payroll_frequency,
            salary_slip.status AS slip_status,
            salary_slip.currency,
            salary_slip.company,
            company.default_currency AS base_currency,
            EXISTS (
                SELECT 1 FROM `tabPayment Entry` payment_entry
                WHERE payment_entry.docstatus = 1
                    AND payment_entry.company = salary_slip.company
                    AND payment_entry.party_type = 'Employee'
                    AND payment_entry.party = salary_slip.employee
            ) AS employee_payment_entry_exists,
            salary_slip.base_gross_pay AS gross_amount,
            salary_slip.base_total_deduction AS deductions,
            COALESCE(NULLIF(salary_slip.base_rounded_total, 0), salary_slip.base_net_pay) AS amount_owed,
            salary_slip.total_working_days AS working_days,
            salary_slip.payment_days,
            salary_slip.absent_days,
            salary_slip.leave_without_pay,
            worker.name AS worker,
            worker.worker_name,
            salary_slip.payroll_frequency AS payment_type,
            worker.farmer,
            worker.custom_farm AS farm
        FROM `tabSalary Slip` salary_slip
        LEFT JOIN `tabCompany` company
            ON company.name = salary_slip.company
        INNER JOIN `tabEmployee` employee
            ON employee.name = salary_slip.employee
        INNER JOIN `tabFarm Worker` worker
            ON worker.custom_employee = employee.name
        WHERE {' AND '.join(conditions)}
        ORDER BY salary_slip.start_date DESC, worker.worker_name
        """,
        tuple(values),
        as_dict=True,
    )


def add_salary_payment_details(salary_rows):
    payroll_entries = list({
        row.payroll_entry for row in salary_rows if row.payroll_entry
    })
    employees = list({row.employee for row in salary_rows if row.employee})
    adjustment_rows = []
    payment_rows = []
    if employees:
        placeholders = ", ".join(["%s"] * len(employees))
        adjustment_rows = frappe.db.sql(
            f"""
            SELECT
                name AS adjustment,
                employee,
                period_start,
                period_end,
                reason
            FROM `tabFarm Worker Payroll Adjustment`
            WHERE
                employee IN ({placeholders})
                AND docstatus = 1
            """,
            tuple(employees),
            as_dict=True,
        )

    if payroll_entries:
        placeholders = ", ".join(["%s"] * len(payroll_entries))
        payment_rows = frappe.db.sql(
            f"""
            SELECT
                account.reference_name AS payroll_entry,
                account.party_type,
                account.party,
                journal.name AS journal_entry,
                journal.company,
                SUM(account.debit - account.credit) AS amount_paid
            FROM `tabJournal Entry Account` account
            INNER JOIN `tabJournal Entry` journal
                ON journal.name = account.parent
            WHERE
                account.parenttype = 'Journal Entry'
                AND account.parentfield = 'accounts'
                AND account.reference_type = 'Payroll Entry'
                AND account.reference_name IN ({placeholders})
                AND journal.docstatus = 1
                AND journal.voucher_type IN ('Bank Entry', 'Cash Entry')
            GROUP BY
                account.reference_name,
                account.party_type,
                account.party,
                journal.name,
                journal.company
            """,
            tuple(payroll_entries),
            as_dict=True,
        )

    slip_counts = {}
    if payment_rows:
        placeholders = ", ".join(["%s"] * len(payroll_entries))
        counts = frappe.db.sql(
            f"""
            SELECT payroll_entry, employee, COUNT(*) AS slip_count
            FROM `tabSalary Slip`
            WHERE payroll_entry IN ({placeholders})
            GROUP BY payroll_entry, employee
            """,
            tuple(payroll_entries),
            as_dict=True,
        )
        for count in counts:
            slip_counts[(count.payroll_entry, count.employee)] = count.slip_count

    direct_paid = {}
    direct_companies = {}
    batch_payments = {}
    references_by_slip = {}
    salary_by_payroll = {}
    for row in salary_rows:
        salary_by_payroll.setdefault(row.payroll_entry, []).append(row)

    for payment in payment_rows:
        if payment.party_type == "Employee" and payment.party:
            key = (payment.payroll_entry, payment.party)
            direct_paid[key] = direct_paid.get(key, 0) + flt(payment.amount_paid)
            direct_companies.setdefault(key, set()).add(payment.company)
            for slip in salary_by_payroll.get(payment.payroll_entry, []):
                if slip.employee == payment.party:
                    references_by_slip.setdefault(slip.salary_slip, set()).add(
                        payment.journal_entry
                    )
        else:
            batch_payments.setdefault(payment.payroll_entry, []).append(payment)

    rows = []
    for salary in salary_rows:
        owed = flt(salary.amount_owed)
        paid = direct_paid.get((salary.payroll_entry, salary.employee), 0)
        adjustment = next(
            (
                row
                for row in adjustment_rows
                if row.employee == salary.employee
                and getdate(row.period_start) == getdate(salary.start_date)
                and getdate(row.period_end) == getdate(salary.end_date)
            ),
            None,
        )

        employee_slip_count = slip_counts.get((salary.payroll_entry, salary.employee), 0)
        allocation_unknown = (
            ((salary.payroll_entry, salary.employee) in direct_paid and employee_slip_count != 1)
            or not salary.get("base_currency")
            or not salary.get("company")
            or not salary.get("payroll_entry")
            or bool(salary.get("employee_payment_entry_exists"))
        )
        if (salary.payroll_entry, salary.employee) in direct_companies:
            allocation_unknown |= direct_companies[(salary.payroll_entry, salary.employee)] != {salary.company}
        for payment in batch_payments.get(salary.payroll_entry, []):
            eligible_count = sum(
                count
                for (payroll, _employee), count in slip_counts.items()
                if payroll == salary.payroll_entry
            )
            if payment.company != salary.company:
                allocation_unknown = True
            elif eligible_count == 1 and employee_slip_count == 1:
                paid += flt(payment.amount_paid)
                references_by_slip.setdefault(salary.salary_slip, set()).add(
                    payment.journal_entry
                )
            else:
                allocation_unknown = True

        paid = None if allocation_unknown else flt(paid)
        balance = None if allocation_unknown else max(owed - paid, 0)
        if allocation_unknown:
            status = _("Payment allocation unknown")
        elif balance <= 0.005:
            status = _("Paid")
        elif salary.slip_status == "Withheld":
            status = _("Withheld")
        elif paid > 0:
            status = _("Partially Paid")
        else:
            status = _("Unpaid")

        rows.append({
            "worker": salary.worker,
            "worker_name": salary.worker_name,
            "employee": salary.employee,
            "payment_type": salary.payment_type,
            "farmer": salary.farmer,
            "farm": salary.farm,
            "source_company": salary.company,
            "currency": salary.base_currency,
            "period_start": salary.start_date,
            "period_end": salary.end_date,
            "record_type": _("HRMS Salary Slip ({0})").format(
                salary.payroll_frequency or salary.payment_type
            ),
            "source_doctype": "Salary Slip",
            "source_record": salary.salary_slip,
            "gross_amount": flt(salary.gross_amount),
            "deductions": flt(salary.deductions),
            "payroll_adjustment": adjustment.adjustment if adjustment else "",
            "adjustment_reason": adjustment.reason if adjustment else "",
            "amount_owed": owed,
            "amount_paid": paid,
            "outstanding": balance,
            "invoice_status": "",
            "settlement_status": status,
            "payment_references": ", ".join(
                sorted(references_by_slip.get(salary.salary_slip, set()))
            ),
            "working_days": salary.working_days,
            "payment_days": salary.payment_days,
            "absent_days": salary.absent_days,
            "leave_without_pay": salary.leave_without_pay,
        })

    return rows


def get_monthly_invoice_rows(filters, farmer_scope):
    if filters.get("payment_type") and filters.payment_type != "Monthly":
        return []

    conditions = [
        "invoice.docstatus IN (0, 1)",
        "invoice.custom_salary_month IS NOT NULL",
        "worker.payment_type = 'Monthly'",
        "invoice.custom_farm_worker_assignment IS NULL",
    ]
    values = []
    add_filter(conditions, values, "worker.farmer", farmer_scope)
    add_filter(conditions, values, "worker.farmer", filters.get("farmer"))
    add_filter(conditions, values, "invoice.custom_farm", filters.get("farm"))
    add_filter(conditions, values, "worker.name", filters.get("worker"))
    add_filter(conditions, values, "worker.payment_type", filters.get("payment_type"))
    if filters.get("from_date"):
        conditions.append("invoice.custom_salary_month >= %s")
        values.append(filters.from_date)
    if filters.get("to_date"):
        conditions.append("invoice.custom_salary_month <= %s")
        values.append(filters.to_date)

    return frappe.db.sql(
        f"""
        SELECT
            invoice.name AS invoice,
            invoice.docstatus,
            invoice.custom_salary_month,
            invoice.custom_farmer AS farmer,
            invoice.custom_farm AS farm,
            invoice.custom_farm_worker AS worker,
            invoice.currency,
            invoice.company,
            company.default_currency AS base_currency,
            invoice.base_grand_total AS gross_amount,
            invoice.base_grand_total AS amount_owed,
            invoice.outstanding_amount * invoice.conversion_rate AS invoice_outstanding,
            worker.worker_name,
            worker.payment_type,
            worker.custom_employee
        FROM `tabPurchase Invoice` invoice
        LEFT JOIN `tabCompany` company
            ON company.name = invoice.company
        INNER JOIN `tabFarm Worker` worker
            ON worker.name = invoice.custom_farm_worker
        WHERE {' AND '.join(conditions)}
        ORDER BY invoice.custom_salary_month DESC, worker.worker_name
        """,
        tuple(values),
        as_dict=True,
    )


def add_monthly_invoice_details(invoice_rows, salary_rows):
    payment_references = get_invoice_payment_references(
        {row.invoice for row in invoice_rows}
    )
    slips_by_worker_month = {}
    for slip in salary_rows:
        if slip.payment_type != "Monthly":
            continue
        slips_by_worker_month.setdefault(slip.worker, []).append(slip)

    invoice_counts = {}
    for invoice in invoice_rows:
        month = getdate(invoice.custom_salary_month).strftime("%Y-%m")
        key = (invoice.worker, month)
        invoice_counts[key] = invoice_counts.get(key, 0) + 1

    rows = []
    for invoice in invoice_rows:
        month = getdate(invoice.custom_salary_month).strftime("%Y-%m")
        month_start = getdate(invoice.custom_salary_month).replace(day=1)
        month_end = month_start.replace(
            day=calendar.monthrange(month_start.year, month_start.month)[1]
        )
        duplicate_slips = [
            slip
            for slip in slips_by_worker_month.get(invoice.worker, [])
            if getdate(slip.start_date) <= month_end
            and getdate(slip.end_date) >= month_start
        ]
        duplicate = bool(
            (invoice.custom_employee and duplicate_slips)
            or invoice_counts.get(
                (invoice.worker, month),
                0,
            ) > 1
        )
        owed = flt(invoice.amount_owed)
        paid = (
            max(owed - flt(invoice.invoice_outstanding), 0)
            if invoice.docstatus == 1
            else 0
        )
        balance = max(owed - paid, 0)

        if duplicate:
            owed_for_totals = paid_for_totals = balance_for_totals = None
            status = _("Possible duplicate - excluded from totals")
        elif not invoice.get("base_currency") or not invoice.get("company"):
            owed_for_totals = owed
            paid_for_totals = balance_for_totals = None
            status = _("Currency unverified")
        else:
            owed_for_totals = owed
            paid_for_totals = paid
            balance_for_totals = balance
            if balance <= 0.005:
                status = _("Paid")
            elif paid > 0:
                status = _("Partially Paid")
            elif invoice.docstatus == 0:
                status = _("Draft Invoice")
            else:
                status = _("Unpaid")

        rows.append({
            "worker": invoice.worker,
            "worker_name": invoice.worker_name,
            "payment_type": invoice.payment_type,
            "farmer": invoice.farmer,
            "farm": invoice.farm,
            "source_company": invoice.company,
            "currency": invoice.base_currency,
            "period_start": invoice.custom_salary_month,
            "period_end": invoice.custom_salary_month,
            "record_type": _("Monthly Supplier Invoice"),
            "source_doctype": "Purchase Invoice",
            "source_record": invoice.invoice,
            "purchase_invoice": invoice.invoice,
            "gross_amount": owed,
            "deductions": 0,
            "amount_owed": owed_for_totals,
            "amount_paid": paid_for_totals,
            "outstanding": balance_for_totals,
            "invoice_status": _("Draft") if invoice.docstatus == 0 else _("Submitted"),
            "settlement_status": status,
            "payment_references": ", ".join(
                sorted(payment_references.get(invoice.invoice, []))
            ),
        })

    return rows


def get_invoice_payment_references(invoice_names):
    if not invoice_names:
        return {}
    invoice_names = list(invoice_names)
    placeholders = ", ".join(["%s"] * len(invoice_names))
    rows = frappe.db.sql(
        f"""
        SELECT
            reference.reference_name AS invoice,
            GROUP_CONCAT(DISTINCT payment.name ORDER BY payment.name) AS payment_refs
        FROM `tabPayment Entry Reference` reference
        INNER JOIN `tabPayment Entry` payment
            ON payment.name = reference.parent
        WHERE
            reference.parenttype = 'Payment Entry'
            AND reference.parentfield = 'references'
            AND reference.reference_doctype = 'Purchase Invoice'
            AND reference.reference_name IN ({placeholders})
            AND payment.docstatus = 1
        GROUP BY reference.reference_name
        """,
        tuple(invoice_names),
        as_dict=True,
    )
    return {
        row.invoice: [name for name in (row.payment_refs or "").split(",") if name]
        for row in rows
    }


def add_filter(conditions, values, field, value):
    if value:
        conditions.append(f"{field} = %s")
        values.append(value)
