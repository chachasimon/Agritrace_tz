# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import calendar

import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate

from agritrace_tz.agritrace_tz.worker_payroll import (
    validate_farm_worker_employee_link,
    validate_fixed_worker_invoice_route,
)


class FarmWorker(Document):

    def validate(self):
        self.set_default_status()
        self.validate_farmer()
        validate_farm_worker_employee_link(self)

    def set_default_status(self):
        if not self.status:
            self.status = "Active"

    def validate_farmer(self):
        if not self.farmer:
            frappe.throw(
                "Please select the Farmer responsible for this worker."
            )

        farmer_status = frappe.db.get_value(
            "Farmer",
            self.farmer,
            "status"
        )

        if farmer_status is None:
            frappe.throw("The selected Farmer does not exist.")

        if farmer_status != "Active":
            frappe.throw(
                "Workers can only be registered under an active Farmer."
            )


# ============================================================
# MONTHLY WORKER SALARY INVOICE GENERATION
# ============================================================

@frappe.whitelist()
def generate_monthly_salary_invoice(worker_name, salary_month):
    """
    Generate one Draft Purchase Invoice for a Monthly Farm Worker
    for the selected calendar month.
    """

    # 1. Load the worker and check permission.
    worker = frappe.get_doc("Farm Worker", worker_name)
    worker.check_permission("write")

    # 2. Only active Monthly workers are eligible.
    if worker.payment_type != "Monthly":
        frappe.throw(
            "Monthly salary invoices can only be generated "
            "for Monthly payment workers."
        )

    validate_fixed_worker_invoice_route(worker)

    if worker.status != "Active":
        frappe.throw(
            "Only active Farm Workers can receive monthly salary invoices."
        )

    # 3. Validate salary amount.
    salary_amount = flt(worker.default_wage)

    if salary_amount <= 0:
        frappe.throw(
            "The worker's Default Wage must be greater than zero."
        )

    # 4. Validate the worker's Supplier.
    if not worker.supplier:
        frappe.throw(
            "Please link a Supplier to this Monthly Farm Worker."
        )

    supplier_group = frappe.db.get_value(
        "Supplier",
        worker.supplier,
        "supplier_group"
    )

    if supplier_group is None:
        frappe.throw(
            "The worker's selected Supplier does not exist."
        )

    if supplier_group != "Farm Worker":
        frappe.throw(
            "The worker's Supplier must belong to "
            "the Farm Worker Supplier Group."
        )

    # 5. Validate Farmer and Farm.
    if not worker.farmer or not worker.custom_farm:
        frappe.throw(
            "The worker must have both a Farmer and a Farm assigned."
        )

    farm_farmer = frappe.db.get_value(
        "Farm",
        worker.custom_farm,
        "farmer"
    )

    if farm_farmer != worker.farmer:
        frappe.throw(
            "The worker's selected Farm does not belong "
            "to the selected Farmer."
        )

    # 6. Validate and calculate the salary month.
    if not salary_month:
        frappe.throw("Please select a Salary Month.")

    salary_month = getdate(salary_month)
    first_day = salary_month.replace(day=1)

    last_day_number = calendar.monthrange(
        first_day.year,
        first_day.month
    )[1]

    last_day = first_day.replace(day=last_day_number)

    # 7. Prevent duplicate invoices, including cancelled invoices.
    existing_invoice = frappe.db.get_value(
        "Purchase Invoice",
        {
            "custom_farm_worker": worker.name,
            "custom_salary_month": ["between", [first_day, last_day]],
            "docstatus": ["in", [0, 1, 2]]
        },
        "name"
    )

    if existing_invoice:
        frappe.throw(
            f"A salary invoice already exists for "
            f"{worker.worker_name} for {first_day.strftime('%B %Y')}: "
            f"{existing_invoice}. "
            "A second invoice cannot be generated for this month."
        )

    # 8. Load company configuration.
    company = frappe.defaults.get_global_default("company")

    if not company:
        frappe.throw(
            "Please configure the default Company before generating "
            "salary invoices."
        )

    if not frappe.db.exists("Company", company):
        frappe.throw("The configured Company does not exist.")

    cost_center = frappe.db.get_value(
        "Company",
        company,
        "cost_center"
    )

    if not cost_center:
        frappe.throw(
            "Please configure a default Cost Center for the Company."
        )

    # 9. Validate the Monthly Labour Item.
    item_code = "FARM-LABOUR-MONTHLY"

    item = frappe.db.get_value(
        "Item",
        item_code,
        ["is_stock_item", "is_purchase_item", "disabled"],
        as_dict=True
    )

    if not item:
        frappe.throw(
            f"Item {item_code} does not exist."
        )

    if item.is_stock_item or not item.is_purchase_item or item.disabled:
        frappe.throw(
            "The Monthly Farm Labour Item must be an active, "
            "non-stock Purchase Item."
        )

    # 10. Load the Item Default accounting configuration.
    item_default = frappe.db.get_value(
        "Item Default",
        {
            "parent": item_code,
            "company": company
        },
        ["expense_account", "buying_cost_center"],
        as_dict=True
    )

    if not item_default or not item_default.expense_account:
        frappe.throw(
            "Please configure the Expense Account for "
            "FARM-LABOUR-MONTHLY in Item Defaults."
        )

    expense_account = item_default.expense_account
    item_cost_center = item_default.buying_cost_center or cost_center

    # 11. Create the Purchase Invoice.
    invoice = frappe.new_doc("Purchase Invoice")

    invoice.naming_series = "ACC-PINV-.YYYY.-"
    invoice.company = company
    invoice.supplier = worker.supplier

    invoice.posting_date = first_day
    invoice.posting_time = frappe.utils.nowtime()
    invoice.set_posting_time = 1
    invoice.due_date = last_day

    invoice.custom_farm_worker = worker.name
    invoice.custom_salary_month = first_day

    # Required by AgriTrace ownership validation.
    invoice.custom_farmer = worker.farmer
    invoice.custom_farm = worker.custom_farm

    # 12. Add the monthly salary as a service item.
    invoice.append(
        "items",
        {
            "item_code": item_code,
            "qty": 1,
            "rate": salary_amount,
            "expense_account": expense_account,
            "cost_center": item_cost_center
        }
    )

    # 13. Let ERPNext populate accounting defaults and calculate totals.
    invoice.run_method("set_missing_values")
    invoice.run_method("calculate_taxes_and_totals")

    # 14. Insert as Draft. Do not submit automatically.
    invoice.insert()

    return {
        "name": invoice.name,
        "supplier": invoice.supplier,
        "worker": worker.name,
        "salary_month": first_day,
        "posting_date": invoice.posting_date,
        "due_date": invoice.due_date,
        "amount": invoice.grand_total,
        "status": invoice.status
    }