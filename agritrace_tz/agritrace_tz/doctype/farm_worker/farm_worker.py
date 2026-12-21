# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from agritrace_tz.agritrace_tz.worker_payroll import validate_farm_worker_employee_link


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


@frappe.whitelist()
def generate_monthly_salary_invoice(worker_name, salary_month):
    frappe.throw(
        "Fixed-wage Farm Workers must be paid through HRMS payroll, "
        "not a Supplier Purchase Invoice."
    )