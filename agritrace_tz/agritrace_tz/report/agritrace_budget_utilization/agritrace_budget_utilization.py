from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import flt, getdate

from agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation.agritrace_farm_ledger_allocation import (
    get_data as get_ledger_data,
    validate_filters,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    currency = validate_filters(filters)
    for doctype, permission in (
        ("Farm Budget", "report"), ("Farm Budget Account Mapping", "read"),
        ("Farm Cost Center Mapping", "read"), ("Account", "read"),
    ):
        if not frappe.has_permission(doctype, permission):
            frappe.throw(_("{0} {1} permission is required.").format(doctype, permission), frappe.PermissionError)

    columns = [
        {"label": _("Budget"), "fieldname": "budget", "fieldtype": "Link", "options": "Farm Budget", "width": 150},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 130},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 130},
        {"label": _("Crop Cycle"), "fieldname": "crop_cycle", "fieldtype": "Link", "options": "Crop Cycle", "width": 140},
        {"label": _("Budget Start"), "fieldname": "start_date", "fieldtype": "Date", "width": 110},
        {"label": _("Budget End"), "fieldname": "end_date", "fieldtype": "Date", "width": 110},
        {"label": _("Type"), "fieldname": "budget_type", "fieldtype": "Data", "width": 90},
        {"label": _("Category"), "fieldname": "category", "fieldtype": "Data", "width": 120},
        {"label": _("Planned"), "fieldname": "planned", "fieldtype": "Currency", "options": "currency", "width": 120},
        {"label": _("Mapped Ledger Actual"), "fieldname": "actual", "fieldtype": "Currency", "options": "currency", "width": 150},
        {"label": _("Mapped % of Plan"), "fieldname": "percentage", "fieldtype": "Percent", "width": 130},
        {"label": _("Attribution Status"), "fieldname": "attribution_status", "fieldtype": "Data", "width": 190},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 90},
    ]
    return columns, get_data(filters, currency), _(
        "Date filters select overlapping budgets; each selected budget uses its full dates. "
        "Only explicitly mapped accounts and dedicated Cost Centers are included. "
        "Mapped actuals and percentages are partial, not complete utilization; "
        "missing or ambiguous attribution remains unknown. Budgets without the selected "
        "Accounting Company are excluded. Entries from Payment Entries and Period Closing "
        "Vouchers are excluded. Changing mappings or budget data can change historical views."
    )


def get_data(filters, currency):
    budgets = frappe.get_list(
        "Farm Budget",
        filters={
            "company": filters.company,
            "status": ["in", ["Approved", "Active", "Completed"]],
        },
        fields=["name", "farmer", "farm", "crop_cycle", "budget_start_date", "budget_end_date"],
        limit_page_length=0,
    )
    selected = [
        budget for budget in budgets
        if getdate(budget.budget_start_date) <= getdate(filters.to_date)
        and getdate(budget.budget_end_date) >= getdate(filters.from_date)
    ]
    if not selected:
        return []
    selected_names = {budget.name for budget in selected}
    period_start = min(getdate(budget.budget_start_date) for budget in selected)
    period_end = max(getdate(budget.budget_end_date) for budget in selected)
    budgets = [
        budget for budget in budgets
        if getdate(budget.budget_start_date) <= period_end
        and getdate(budget.budget_end_date) >= period_start
    ]
    budget_names = [budget.name for budget in budgets]
    farms = frappe.get_list(
        "Farm", filters={"name": ["in", list({budget.farm for budget in budgets})]},
        fields=["name", "farmer"], limit_page_length=0,
    )
    owners = {farm.name: farm.farmer for farm in farms}
    cycles = frappe.get_list(
        "Crop Cycle",
        filters={"name": ["in", list({budget.crop_cycle for budget in budgets if budget.crop_cycle})]},
        fields=["name", "farmer", "farm"], limit_page_length=0,
    ) if any(budget.crop_cycle for budget in budgets) else []
    cycles_by_name = {cycle.name: cycle for cycle in cycles}
    for budget in budgets:
        cycle = cycles_by_name.get(budget.crop_cycle) if budget.crop_cycle else None
        if owners.get(budget.farm) != budget.farmer or (
            budget.crop_cycle and (not cycle or cycle.farm != budget.farm or cycle.farmer != budget.farmer)
        ):
            frappe.throw(_("A Farm Budget has inaccessible or inconsistent ownership."))

    lines = frappe.db.sql(
        """
        SELECT parent, budget_type, budget_category, planned_amount
        FROM `tabFarm Budget Line`
        WHERE parent IN %(budgets)s AND parenttype = 'Farm Budget' AND parentfield = 'budget_table'
        """,
        {"budgets": tuple(budget_names)},
        as_dict=True,
    )
    mappings = frappe.get_list(
        "Farm Budget Account Mapping",
        filters={"farm_budget": ["in", budget_names], "docstatus": 1},
        fields=["name", "farm_budget", "company", "farmer", "farm", "budget_type", "budget_category", "account"],
        limit_page_length=0,
    )
    account_names = list({mapping.account for mapping in mappings})
    accounts = frappe.get_list(
        "Account", filters={"name": ["in", account_names]},
        fields=["name", "company", "root_type", "is_group"], limit_page_length=0,
    ) if account_names else []
    centers = frappe.get_list(
        "Farm Cost Center Mapping",
        filters={"company": filters.company, "docstatus": 1, "valid_from": ["<=", period_end]},
        fields=["farm", "crop_cycle", "valid_from", "valid_to"],
        limit_page_length=0,
    ) if mappings else []
    ledger_filters = frappe._dict(
        company=filters.company,
        from_date=period_start,
        to_date=period_end,
    )
    ledger = get_ledger_data(ledger_filters, currency, group_by_detail=True) if mappings else []
    return allocate(budgets, lines, mappings, accounts, centers, ledger, filters, currency, selected_names)


def has_period_coverage(budget, centers):
    start = getdate(budget.budget_start_date)
    end = getdate(budget.budget_end_date)
    intervals = sorted(
        (getdate(center.valid_from), getdate(center.valid_to) if center.valid_to else end)
        for center in centers
        if center.farm == budget.farm
        and (not budget.crop_cycle or center.crop_cycle == budget.crop_cycle)
    )
    next_day = start
    for first, last in intervals:
        if last < next_day:
            continue
        if first > next_day:
            return False
        if last >= end:
            return True
        next_day = last + timedelta(days=1)
    return False


def allocate(budgets, lines, mappings, accounts, centers, ledger, filters, currency, selected_names=None):
    budgets_by_name = {budget.name: budget for budget in budgets}
    accounts_by_name = {account.name: account for account in accounts}
    rows = {}
    for line in lines:
        budget = budgets_by_name[line.parent]
        if line.budget_type not in {"Income", "Expense"} or flt(line.planned_amount) < 0:
            frappe.throw(_("A Farm Budget line has an invalid type or planned amount."))
        key = (line.parent, line.budget_type, line.budget_category)
        row = rows.setdefault(key, {
            "budget": budget.name, "farmer": budget.farmer, "farm": budget.farm,
            "crop_cycle": budget.crop_cycle, "start_date": budget.budget_start_date,
            "end_date": budget.budget_end_date, "budget_type": line.budget_type,
            "category": line.budget_category, "planned": 0, "actual": 0,
            "currency": currency, "_mapping_count": 0, "_unknown": not has_period_coverage(budget, centers),
        })
        row["planned"] += flt(line.planned_amount)

    by_account = {}
    seen = {}
    for mapping in mappings:
        key = (mapping.farm_budget, mapping.budget_type, mapping.budget_category)
        budget = budgets_by_name.get(mapping.farm_budget)
        row = rows.get(key)
        if not budget or not row:
            frappe.throw(_("A submitted budget account mapping no longer matches a budget category."))
        account = accounts_by_name.get(mapping.account)
        valid = (
            mapping.company == filters.company and mapping.farmer == budget.farmer
            and mapping.farm == budget.farm and account and account.company == filters.company
            and account.root_type == mapping.budget_type and not account.is_group
        )
        account_key = (mapping.farm_budget, mapping.account)
        duplicate = account_key in seen
        if duplicate:
            rows[seen[account_key]]["_unknown"] = True
        else:
            seen[account_key] = key
        if not valid or duplicate:
            row["_unknown"] = True
        row["_mapping_count"] += 1
        by_account.setdefault(mapping.account, []).append((key, budget))

    for entry in ledger:
        candidates = []
        for key, budget in by_account.get(entry["account"], []):
            if not (getdate(budget.budget_start_date) <= getdate(entry["posting_date"]) <= getdate(budget.budget_end_date)):
                continue
            if entry["allocation"] == _("Mapped"):
                if entry["farm"] != budget.farm or entry["farmer"] != budget.farmer:
                    continue
                if budget.crop_cycle and entry.get("crop_cycle") != budget.crop_cycle:
                    if not entry.get("crop_cycle"):
                        rows[key]["_unknown"] = True
                    continue
            candidates.append(key)
        if entry["allocation"] != _("Mapped") or len(candidates) > 1:
            for key in candidates:
                rows[key]["_unknown"] = True
        elif len(candidates) == 1:
            key = candidates[0]
            rows[key]["actual"] += flt(entry["income"] if key[1] == "Income" else entry["expense"])

    result = []
    for row in rows.values():
        if selected_names is not None and row["budget"] not in selected_names:
            continue
        if filters.get("farmer") and row["farmer"] != filters.farmer:
            continue
        if filters.get("farm") and row["farm"] != filters.farm:
            continue
        if not row.pop("_mapping_count"):
            row["actual"] = None
            row["attribution_status"] = _("No account mapping")
        elif row.pop("_unknown"):
            row["actual"] = None
            row["attribution_status"] = _("Attribution unknown")
        else:
            row["attribution_status"] = _("Mapped accounts only")
        row.pop("_unknown", None)
        row["percentage"] = 100 * row["actual"] / row["planned"] if row["actual"] is not None and row["planned"] else None
        result.append(row)
    return sorted(result, key=lambda row: (row["budget"], row["budget_type"], row["category"] or ""))
