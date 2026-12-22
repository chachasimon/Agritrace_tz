import frappe
from frappe import _
from frappe.utils import flt

from agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation import agritrace_farm_ledger_allocation as ledger
from agritrace_tz.agritrace_tz.report.agritrace_worker_payment_summary import agritrace_worker_payment_summary as payroll
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters=None):
    filters = frappe._dict(filters or {})
    restrict_manager_farm(filters)
    currency = ledger.validate_filters(filters)
    if not frappe.has_permission("Payroll Entry", "read"):
        frappe.throw(_("Payroll Entry read permission is required."), frappe.PermissionError)
    payroll_filters = frappe._dict({
        key: filters.get(key) for key in ("company", "from_date", "to_date", "farm")
    })
    records, _message = payroll.get_payroll_records(payroll_filters)
    journals = complete_payroll_journals(records, filters.company)
    rows = []
    if journals:
        for row in ledger.get_data(filters, currency, group_by_voucher=True):
            if row["voucher_type"] != "Journal Entry" or row["voucher_no"] not in journals:
                continue
            if not row["expense"]:
                continue
            info = journals[row["voucher_no"]]
            rows.append({
                "allocation": row["allocation"], "farmer": row["farmer"],
                "farm": row["farm"], "cost_center": row["cost_center"],
                "journal_entry": row["voucher_no"], "payroll_entry": info.name,
                "period_start": info.start_date, "period_end": info.end_date,
                "expense": flt(row["expense"]), "currency": currency,
            })
    columns = [
        {"label": _("Attribution"), "fieldname": "allocation", "fieldtype": "Data", "width": 190},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Cost Center"), "fieldname": "cost_center", "fieldtype": "Link", "options": "Cost Center", "width": 150},
        {"label": _("Payroll Entry"), "fieldname": "payroll_entry", "fieldtype": "Link", "options": "Payroll Entry", "width": 150},
        {"label": _("Accrual Journal"), "fieldname": "journal_entry", "fieldtype": "Link", "options": "Journal Entry", "width": 150},
        {"label": _("Payroll Start"), "fieldname": "period_start", "fieldtype": "Date", "width": 110},
        {"label": _("Payroll End"), "fieldname": "period_end", "fieldtype": "Date", "width": 110},
        {"label": _("Accrual Expense (Partial)"), "fieldname": "expense", "fieldtype": "Currency", "options": "currency", "width": 160},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 90},
    ]
    message = _(
        "Partial recognized expense from accessible, submitted Payroll Entry accrual "
        "Journal Entries linked to submitted Daily, Weekly or Monthly Farm Worker "
        "Salary Slips. A journal is excluded unless every linked Salary Slip is in "
        "the selected accessible worker cohort and its Payroll Entry agrees. "
        "Expenses are assigned to Farms only through verified effective-dated Cost "
        "Center mappings; unallocated entries are omitted by Farm/Farmer filters. "
        "A journal may combine employees, so its expense is not an individual salary, "
        "deduction, payment or outstanding balance. Employer-contribution journals "
        "and slips without a linked accrual journal are excluded. Posting dates filter "
        "the GL; payroll periods overlap the selected dates."
    )
    if set(journals) - {row["journal_entry"] for row in rows}:
        message += " " + _(
            "Some eligible accrual journals have no accessible Expense GL entries "
            "in this scope; review accounting setup and permissions."
        )
    return columns, rows, message


def complete_payroll_journals(records, company):
    names = {row["source_record"] for row in records}
    if not names:
        return {}
    visible = frappe.get_list(
        "Salary Slip", filters={"name": ["in", list(names)], "docstatus": 1},
        fields=["name", "journal_entry"], limit_page_length=0,
    )
    journal_names = {row.journal_entry for row in visible if row.journal_entry}
    if not journal_names:
        return {}
    all_slips = frappe.get_all(
        "Salary Slip", filters={"journal_entry": ["in", list(journal_names)]},
        fields=["name", "journal_entry", "payroll_entry", "company", "docstatus"], limit_page_length=0,
    )
    references = frappe.get_all(
        "Journal Entry Account",
        filters={"parent": ["in", list(journal_names)], "parenttype": "Journal Entry",
                 "reference_type": "Payroll Entry"},
        fields=["parent", "reference_name"], limit_page_length=0,
    )
    grouped = {}
    for slip in all_slips:
        grouped.setdefault(slip.journal_entry, []).append(slip)
    refs = {}
    for ref in references:
        refs.setdefault(ref.parent, set()).add(ref.reference_name)
    candidates = {}
    for journal, slips in grouped.items():
        payroll_entries = {slip.payroll_entry for slip in slips}
        if (
            all(slip.docstatus == 1 and slip.company == company and slip.name in names for slip in slips)
            and len(payroll_entries) == 1 and None not in payroll_entries and "" not in payroll_entries
            and refs.get(journal) == payroll_entries
        ):
            candidates[journal] = next(iter(payroll_entries))
    if not candidates:
        return {}
    visible_journals = set(frappe.get_list(
        "Journal Entry", filters={"name": ["in", list(candidates)], "docstatus": 1,
                                  "company": company, "voucher_type": "Journal Entry"},
        pluck="name", limit_page_length=0,
    ))
    entries = frappe.get_list(
        "Payroll Entry", filters={"name": ["in", list(candidates.values())], "docstatus": 1, "company": company},
        fields=["name", "start_date", "end_date"], limit_page_length=0,
    )
    by_name = {row.name: row for row in entries}
    return {
        journal: by_name[entry] for journal, entry in candidates.items()
        if journal in visible_journals and entry in by_name
    }
