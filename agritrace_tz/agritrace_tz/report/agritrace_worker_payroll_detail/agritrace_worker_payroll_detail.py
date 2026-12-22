import frappe
from frappe import _

from agritrace_tz.agritrace_tz.report.agritrace_worker_payment_summary.agritrace_worker_payment_summary import (
    get_payroll_records,
)


def execute(filters=None):
    records, message = get_payroll_records(frappe._dict(filters or {}))
    columns = [
        {"label": _("Employee"), "fieldname": "employee", "fieldtype": "Link", "options": "Employee", "width": 140},
        {"label": _("Worker"), "fieldname": "worker", "fieldtype": "Link", "options": "Farm Worker", "width": 140},
        {"label": _("Current Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 130},
        {"label": _("Current Farm (Not Cost Attribution)"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 180},
        {"label": _("Salary Slip"), "fieldname": "source_record", "fieldtype": "Link", "options": "Salary Slip", "width": 160},
        {"label": _("Period Start"), "fieldname": "period_start", "fieldtype": "Date", "width": 105},
        {"label": _("Period End"), "fieldname": "period_end", "fieldtype": "Date", "width": 105},
        {"label": _("Frequency"), "fieldname": "payment_type", "fieldtype": "Data", "width": 100},
        {"label": _("Company"), "fieldname": "source_company", "fieldtype": "Link", "options": "Company", "width": 140},
        {"label": _("Gross Payroll"), "fieldname": "gross_amount", "fieldtype": "Currency", "options": "currency", "width": 130},
        {"label": _("Deductions"), "fieldname": "deductions", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Net Payable"), "fieldname": "amount_owed", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Paid"), "fieldname": "amount_paid", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Outstanding"), "fieldname": "outstanding", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Payment Status"), "fieldname": "settlement_status", "fieldtype": "Data", "width": 160},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 90},
    ]
    return columns, records, message + " " + _(
        "Current Farm is a worker profile field, not evidence that the whole Salary "
        "Slip is attributable to that Farm or to an Agricultural Activity. No "
        "historical Farm or activity cost allocation is inferred. Gross Salary Slip "
        "pay is not necessarily the complete accounting expense."
    )
