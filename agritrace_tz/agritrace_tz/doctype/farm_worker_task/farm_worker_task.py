import frappe
from frappe.model.document import Document
from frappe.utils import flt


class FarmWorkerTask(Document):

    def validate(self):
        self.validate_activity_type()
        self.validate_quantity()
        self.set_rate_per_task()
        self.calculate_wages()
        self.validate_amount_paid()
        self.update_payment_status()

    def validate_activity_type(self):
        if not self.activity_type:
            frappe.throw("Activity Type is required.")

        activity = frappe.db.get_value(
            "Farm Activity Type",
            self.activity_type,
            ["wage_per_acre", "is_active"],
            as_dict=True
        )

        if not activity:
            frappe.throw("Selected Farm Activity Type does not exist.")

        if not activity.is_active:
            frappe.throw("Selected Activity Type is not active.")

        if flt(activity.wage_per_acre) <= 0:
            frappe.throw(
                "The selected Activity Type must have a valid Wage per Acre."
            )

    def validate_quantity(self):
        if flt(self.quantity_worked) < 0:
            frappe.throw("Acres Worked cannot be negative.")

        if self.completion_status == "Complete":
            if flt(self.quantity_worked) <= 0:
                frappe.throw(
                    "Acres Worked must be greater than zero "
                    "for a completed task."
                )

    def set_rate_per_task(self):
        activity_rate = frappe.db.get_value(
            "Farm Activity Type",
            self.activity_type,
            "wage_per_acre"
        )

        previous = self.get_doc_before_save()

        # New task: use the Activity Type rate if no rate was entered.
        if not previous:
            if flt(self.rate_per_task) <= 0:
                self.rate_per_task = activity_rate
            return

        # If Activity Type changes, fetch its new default rate.
        if previous.activity_type != self.activity_type:
            self.rate_per_task = activity_rate
            return

        # Preserve negotiated rates when Activity Type remains unchanged.
        if flt(self.rate_per_task) <= 0:
            self.rate_per_task = activity_rate

    def calculate_wages(self):
        quantity = flt(self.quantity_worked)
        rate = flt(self.rate_per_task)

        if rate < 0:
            frappe.throw("Rate per Task cannot be negative.")

        self.wages = quantity * rate

    def validate_amount_paid(self):
        amount_paid = flt(self.amount_paid)
        wages = flt(self.wages)

        if amount_paid < 0:
            frappe.throw("Amount Paid cannot be negative.")

        if amount_paid > wages:
            frappe.throw(
                "Amount Paid cannot exceed the Total Wages."
            )

        if amount_paid > 0 and self.completion_status != "Complete":
            frappe.throw(
                "Payment can only be recorded for completed tasks."
            )

    def update_payment_status(self):
        amount_paid = flt(self.amount_paid)
        wages = flt(self.wages)

        if amount_paid <= 0:
            self.payment_status = "Unpaid"

        elif amount_paid >= wages and wages > 0:
            self.payment_status = "Paid"

        else:
            self.payment_status = "Partially paid"