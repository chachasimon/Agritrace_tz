import frappe
from frappe import _
from frappe.model.document import Document


class FarmBudgetAccountMapping(Document):
    def validate(self):
        validate_mapping(self)


def validate_mapping(doc):
    if not all(doc.get(field) for field in (
        "farm_budget", "company", "farmer", "farm", "budget_type", "budget_category", "account"
    )):
        frappe.throw(_("Budget, Company, Farmer, Farm, budget type, category and Account are required."))
    for doctype, name in (
        ("Farm Budget", doc.farm_budget), ("Company", doc.company),
        ("Farmer", doc.farmer), ("Farm", doc.farm), ("Account", doc.account),
    ):
        if not frappe.has_permission(doctype, "read", name):
            frappe.throw(_("You cannot access the selected {0}.").format(doctype), frappe.PermissionError)

    budget = frappe.db.get_value(
        "Farm Budget", doc.farm_budget, ["company", "farmer", "farm", "status"], as_dict=True
    )
    if not budget or (budget.company, budget.farmer, budget.farm) != (doc.company, doc.farmer, doc.farm):
        frappe.throw(_("The Budget must belong to the selected Company, Farmer and Farm."))
    if doc.budget_type not in {"Expense", "Income"}:
        frappe.throw(_("Invalid budget type."))
    account = frappe.db.get_value(
        "Account", doc.account, ["company", "root_type", "is_group"], as_dict=True
    )
    if not account or account.company != doc.company or account.is_group or account.root_type != doc.budget_type:
        frappe.throw(_("Select a non-group Account of the selected Company and budget type."))
    if not frappe.db.exists("Farm Budget Line", {
        "parent": doc.farm_budget,
        "parenttype": "Farm Budget",
        "parentfield": "budget_table",
        "budget_type": doc.budget_type,
        "budget_category": doc.budget_category,
    }):
        frappe.throw(_("The selected category and type must occur in the Farm Budget."))

    if doc.docstatus == 1:
        if budget.status not in {"Approved", "Active", "Completed"}:
            frappe.throw(_("Only an approved, active or completed Farm Budget can be mapped."))
        if not frappe.db.sql("SELECT name FROM `tabAccount` WHERE name = %s FOR UPDATE", doc.account):
            frappe.throw(_("The selected Account no longer exists."))
        duplicate = frappe.db.sql(
            """
            SELECT name FROM `tabFarm Budget Account Mapping`
            WHERE farm_budget = %(budget)s AND account = %(account)s
                AND docstatus = 1 AND name != %(name)s
            LIMIT 1 FOR UPDATE
            """,
            {"budget": doc.farm_budget, "account": doc.account, "name": doc.name or ""},
        )
        if duplicate:
            frappe.throw(_("This Account is already mapped in the selected Farm Budget."))
