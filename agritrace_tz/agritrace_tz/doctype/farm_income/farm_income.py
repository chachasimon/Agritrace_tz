import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, today


class FarmIncome(Document):

    def validate(self):
        self.validate_farmer()
        self.validate_farm()
        self.validate_crop_cycle()
        self.validate_income_date()
        self.validate_amount()
        self.validate_accounting_reference()

    def validate_farmer(self):
        if not self.farmer:
            frappe.throw("Please select a Farmer.")

        if not frappe.db.exists("Farmer", self.farmer):
            frappe.throw("Selected Farmer does not exist.")

    def validate_farm(self):
        if not self.farm:
            frappe.throw("Please select a Farm.")

        farm_farmer = frappe.db.get_value(
            "Farm", self.farm, "farmer"
        )

        if farm_farmer != self.farmer:
            frappe.throw(
                "Selected Farm does not belong to the selected Farmer."
            )

    def validate_crop_cycle(self):
        if self.crop_cycle:
            cycle = frappe.db.get_value(
                "Crop Cycle",
                self.crop_cycle,
                ["farmer", "farm"],
                as_dict=True
            )

            if not cycle:
                frappe.throw("Selected Crop Cycle does not exist.")

            if cycle.farmer != self.farmer:
                frappe.throw(
                    "Selected Crop Cycle belongs to another Farmer."
                )

            if cycle.farm != self.farm:
                frappe.throw(
                    "Selected Crop Cycle belongs to another Farm."
                )

    def validate_income_date(self):
        if self.income_date and getdate(self.income_date) > getdate(today()):
            frappe.throw("Income Date cannot be in the future.")

    def validate_amount(self):
        if flt(self.amount) <= 0:
            frappe.throw("Income Amount must be greater than zero.")

    def validate_accounting_reference(self):
        if not self.custom_accounting_document_type and not self.custom_accounting_document:
            return

        if not self.custom_accounting_document_type:
            frappe.throw("Please select Accounting Document Type.")

        if not self.custom_accounting_document:
            frappe.throw("Please select Accounting Document.")

        if self.custom_accounting_document_type != "Sales Invoice":
            frappe.throw("Only Sales Invoice can be linked to Farm Income.")

        invoice = frappe.get_doc(
            "Sales Invoice",
            self.custom_accounting_document
        )

        if invoice.docstatus != 1:
            frappe.throw(
                "Only Submitted Sales Invoices can be linked."
            )

        if invoice.is_return:
            frappe.throw(
                "Return Sales Invoices cannot be linked as farm income."
            )

        if invoice.get("custom_farmer") != self.farmer:
            frappe.throw(
                "The Sales Invoice belongs to another Farmer."
            )

        if invoice.get("custom_farm") != self.farm:
            frappe.throw(
                "The Sales Invoice belongs to another Farm."
            )

        invoice_income = flt(invoice.base_net_total)

        if invoice_income <= 0:
            frappe.throw(
                "The Sales Invoice has no eligible sales income."
            )

        previous_allocations = frappe.get_all(
            "Farm Income",
            filters={
                "custom_accounting_document_type": "Sales Invoice",
                "custom_accounting_document": invoice.name,
                "name": ["!=", self.name or ""],
                "docstatus": ["!=", 2]
            },
            pluck="amount"
        )

        already_allocated = sum(
            flt(amount) for amount in previous_allocations
        )

        available_amount = invoice_income - already_allocated

        if flt(self.amount) > available_amount:
            frappe.throw(
                f"Farm Income exceeds the remaining Sales Invoice amount. "
                f"Invoice amount: {invoice_income:,.2f}. "
                f"Already allocated: {already_allocated:,.2f}. "
                f"Available amount: {available_amount:,.2f}."
            )