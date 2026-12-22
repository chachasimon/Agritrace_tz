import frappe
from frappe import _
from frappe.utils import flt, getdate

from agritrace_tz.agritrace_tz.permission import is_privileged_user
from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


def execute(filters=None):
    filters = frappe._dict(filters or {})
    currency = validate_filters(filters)

    columns = [
        {"label": _("Allocation"), "fieldname": "allocation", "fieldtype": "Data", "width": 190},
        {"label": _("Farmer"), "fieldname": "farmer", "fieldtype": "Link", "options": "Farmer", "width": 140},
        {"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Farm", "width": 140},
        {"label": _("Cost Center"), "fieldname": "cost_center", "fieldtype": "Link", "options": "Cost Center", "width": 160},
        {"label": _("Ledger Income"), "fieldname": "income", "fieldtype": "Currency", "options": "currency", "width": 140},
        {"label": _("Ledger Expense"), "fieldname": "expense", "fieldtype": "Currency", "options": "currency", "width": 140},
        {"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 100},
    ]
    return columns, get_data(filters, currency), _(
        "Only accessible submitted, non-cancelled income and expense ledger entries "
        "are included. Payment Entries and Period Closing Vouchers are excluded. Submitted effective-dated "
        "Cost Center mappings allocate amounts; missing, conflicting or inaccessible "
        "ownership remains unallocated. With a Farmer or Farm filter, unallocated amounts are "
        "omitted. These figures are not necessarily complete farm profitability."
    )


def validate_filters(filters):
    if not is_privileged_user(frappe.session.user):
        frappe.throw(_("You are not authorized to view farm ledger allocations."))
    restrict_manager_farm(filters)
    if not filters.get("company") or not filters.get("from_date") or not filters.get("to_date"):
        frappe.throw(_("Company and both posting dates are required."))
    if getdate(filters.from_date) > getdate(filters.to_date):
        frappe.throw(_("Posting Date From cannot be after Posting Date To."))
    if not frappe.has_permission("Company", "read", filters.company):
        frappe.throw(_("You cannot access the selected Company."), frappe.PermissionError)
    if not frappe.has_permission("GL Entry", "report"):
        frappe.throw(_("GL Entry report permission is required."), frappe.PermissionError)
    currency = frappe.db.get_value("Company", filters.company, "default_currency")
    if not currency:
        frappe.throw(_("The selected Company has no default currency."))
    return currency


def get_data(filters, currency, group_by_month=False, group_by_detail=False, group_by_voucher=False):
    accounts = frappe.get_list(
        "Account",
        filters={"company": filters.company, "root_type": ["in", ["Income", "Expense"]]},
        fields=["name", "root_type"],
        limit_page_length=0,
    )
    roots = {account.name: account.root_type for account in accounts}
    if not roots:
        return []

    entries = frappe.get_list(
        "GL Entry",
        filters={
            "company": filters.company,
            "posting_date": ["between", [filters.from_date, filters.to_date]],
            "docstatus": 1,
            "is_cancelled": 0,
            "voucher_type": ["not in", ["Payment Entry", "Period Closing Voucher"]],
            "account": ["in", list(roots)],
        },
        fields=["name", "posting_date", "account", "cost_center", "voucher_type",
                "voucher_no", "debit", "credit"],
        distinct=True,
        limit_page_length=0,
    )
    if not entries:
        return []

    mappings = frappe.get_list(
        "Farm Cost Center Mapping",
        filters={
            "company": filters.company,
            "docstatus": 1,
            "valid_from": ["<=", filters.to_date],
        },
        fields=["name", "cost_center", "farm", "crop_cycle", "valid_from", "valid_to"],
        limit_page_length=0,
    )
    by_center = {}
    for mapping in mappings:
        by_center.setdefault(mapping.cost_center, []).append(mapping)

    farm_names = list({mapping.farm for mapping in mappings if mapping.farm})
    farms = frappe.get_list(
        "Farm",
        filters={"name": ["in", farm_names]},
        fields=["name", "farmer"],
        limit_page_length=0,
    ) if farm_names else []
    owners = {farm.name: farm.farmer for farm in farms}
    vouchers = get_accessible_vouchers(entries)

    totals = {}
    for entry in entries:
        day = getdate(entry.posting_date)
        matches = [
            mapping for mapping in by_center.get(entry.cost_center, [])
            if getdate(mapping.valid_from) <= day
            and (not mapping.valid_to or day <= getdate(mapping.valid_to))
        ]
        if len(matches) > 1:
            frappe.throw(_("Overlapping submitted Cost Center mappings must be resolved."))
        mapping = matches[0] if matches else None
        voucher = vouchers.get((entry.voucher_type, entry.voucher_no))
        owner = owners.get(mapping.farm) if mapping else None
        if not mapping:
            allocation = _("Unallocated - no mapping")
        elif not owner or voucher is None or voucher_conflicts(voucher, mapping.farm, owner):
            allocation = _("Unallocated - ownership unverified")
        else:
            allocation = _("Mapped")

        farm = mapping.farm if allocation == _("Mapped") else None
        farmer = owner if farm else None
        if filters.get("farmer") and farmer != filters.farmer:
            continue
        if filters.get("farm") and farm != filters.farm:
            continue
        month = day.strftime("%Y-%m") if group_by_month else None
        cycle = mapping.get("crop_cycle") if farm and mapping else None
        key = (
            allocation, farmer, farm, entry.cost_center, month,
            day if group_by_detail else None,
            entry.account if group_by_detail else None,
            cycle if group_by_detail else None,
            entry.voucher_type if group_by_voucher else None,
            entry.voucher_no if group_by_voucher else None,
        )
        row = totals.setdefault(key, {
            "allocation": allocation,
            "farmer": farmer,
            "farm": farm,
            "cost_center": entry.cost_center,
            "income": 0,
            "expense": 0,
            "currency": currency,
        })
        if group_by_month:
            row["month"] = month
        if group_by_detail:
            row.update({"posting_date": day, "account": entry.account, "crop_cycle": cycle})
        if group_by_voucher:
            row.update({"voucher_type": entry.voucher_type, "voucher_no": entry.voucher_no})
        if roots[entry.account] == "Income":
            row["income"] += flt(entry.credit) - flt(entry.debit)
        else:
            row["expense"] += flt(entry.debit) - flt(entry.credit)
    return list(totals.values())


def get_accessible_vouchers(entries):
    names_by_type = {}
    for entry in entries:
        if entry.voucher_type and entry.voucher_no:
            names_by_type.setdefault(entry.voucher_type, set()).add(entry.voucher_no)

    vouchers = {}
    for doctype, names in names_by_type.items():
        if not frappe.db.exists("DocType", doctype) or not frappe.has_permission(doctype, "read"):
            continue
        meta = frappe.get_meta(doctype)
        fields = ["name"]
        for fieldname, options in (
            ("farm", "Farm"), ("custom_farm", "Farm"),
            ("farmer", "Farmer"), ("custom_farmer", "Farmer"),
        ):
            field = meta.get_field(fieldname)
            if field and field.fieldtype == "Link" and field.options == options:
                fields.append(fieldname)
        conditions = {"name": ["in", list(names)]}
        if meta.is_submittable:
            conditions["docstatus"] = 1
        for voucher in frappe.get_list(
            doctype, filters=conditions, fields=fields, limit_page_length=0
        ):
            vouchers[(doctype, voucher.name)] = voucher
    return vouchers


def voucher_conflicts(voucher, farm, farmer):
    farm_values = {voucher.get(field) for field in ("farm", "custom_farm") if voucher.get(field)}
    farmer_values = {
        voucher.get(field) for field in ("farmer", "custom_farmer") if voucher.get(field)
    }
    return bool((farm_values and farm_values != {farm}) or (farmer_values and farmer_values != {farmer}))
