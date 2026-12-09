import frappe
from frappe.model.document import Document
from frappe.utils import flt


class FarmActivityType(Document):

    def validate(self):
        self.validate_wage_per_acre()

    def validate_wage_per_acre(self):
        if self.is_active and flt(self.wage_per_acre) <= 0:
            frappe.throw(
                "Wage per Acre must be greater than zero "
                "for an active Farm Activity Type."
            )