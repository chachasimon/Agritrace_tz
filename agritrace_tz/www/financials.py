import frappe

from agritrace_tz.agritrace_tz.farmer_portal import get_farmer_portal_context


def get_context(context):
    portal_context = get_farmer_portal_context("/financials", "Financials")
    context.current_user = portal_context["current_user"]
    context.current_farmer = portal_context["current_farmer"]
    context.farmer_name = portal_context["farmer_name"]
    context.page_title = portal_context["page_title"]
    context.no_cache = 1
    context.full_width = True
    incomes = frappe.get_list(
        "Farm Income",
        filters={"farmer": context.current_farmer},
        fields=["name", "farm", "crop_cycle", "income_date", "income_category", "amount", "payment_method"],
        limit_page_length=0,
    )
    expenses = frappe.get_list(
        "Farm Expense",
        filters={"farmer": context.current_farmer},
        fields=["name", "farm", "crop_cycle", "expense_date", "expense_category", "amount", "payment_method"],
        limit_page_length=0,
    )
    context.records = [
        {
            "name": row.name, "kind": "Income", "farm": row.farm, "crop_cycle": row.crop_cycle,
            "date": row.income_date, "category": row.income_category, "amount": row.amount,
            "payment_method": row.payment_method,
        }
        for row in incomes
    ] + [
        {
            "name": row.name, "kind": "Expense", "farm": row.farm, "crop_cycle": row.crop_cycle,
            "date": row.expense_date, "category": row.expense_category, "amount": row.amount,
            "payment_method": row.payment_method,
        }
        for row in expenses
    ]
    context.records.sort(key=lambda row: str(row["date"] or ""), reverse=True)
    context.record_farms = sorted({row["farm"] for row in context.records if row["farm"]})
    context.income_count = len(incomes)
    context.expense_count = len(expenses)
