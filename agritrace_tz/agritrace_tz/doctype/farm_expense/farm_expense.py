import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, today


class FarmExpense(Document):

    def validate(self):
        self.validate_farmer()
        self.validate_farm()
        self.validate_crop_cycle()
        self.validate_expense_date()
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

    def validate_expense_date(self):
        if self.expense_date and getdate(self.expense_date) > getdate(today()):
            frappe.throw("Expense Date cannot be in the future.")

    def validate_amount(self):
        if flt(self.amount) <= 0:
            frappe.throw("Expense Amount must be greater than zero.")

    def validate_accounting_reference(self):
        if not self.custom_accounting_document_type and not self.custom_accounting_document:
            return

        if not self.custom_accounting_document_type:
            frappe.throw("Please select Accounting Document Type.")

        if not self.custom_accounting_document:
            frappe.throw("Please select Accounting Document.")

        if self.custom_accounting_document_type not in [
            "Purchase Invoice",
            "Journal Entry"
        ]:
            frappe.throw("Unsupported Accounting Document Type.")

        accounting_doc = frappe.get_doc(
            self.custom_accounting_document_type,
            self.custom_accounting_document
        )

        if accounting_doc.docstatus != 1:
            frappe.throw(
                "Only Submitted accounting documents can be linked."
            )

        if accounting_doc.get("custom_farmer") != self.farmer:
            frappe.throw(
                "The accounting document belongs to another Farmer."
            )

        if accounting_doc.get("custom_farm") != self.farm:
            frappe.throw(
                "The accounting document belongs to another Farm."
            )

        eligible_amount = self.get_eligible_accounting_amount(
            accounting_doc
        )

        if eligible_amount <= 0:
            frappe.throw(
                "This accounting document has no eligible expense amount."
            )

        previous_allocations = frappe.get_all(
            "Farm Expense",
            filters={
                "custom_accounting_document_type": self.custom_accounting_document_type,
                "custom_accounting_document": self.custom_accounting_document,
                "name": ["!=", self.name or ""],
                "docstatus": ["!=", 2]
            },
            pluck="amount"
        )

        already_allocated = sum(
            flt(amount) for amount in previous_allocations
        )

        available_amount = eligible_amount - already_allocated

        if flt(self.amount) > available_amount:
            frappe.throw(
                f"Expense amount exceeds the remaining eligible amount. "
                f"Eligible: {eligible_amount:,.2f}, "
                f"Already allocated: {already_allocated:,.2f}, "
                f"Available: {available_amount:,.2f}."
            )

    def get_eligible_accounting_amount(self, accounting_doc):
        if self.custom_accounting_document_type == "Purchase Invoice":
            if accounting_doc.is_return:
                frappe.throw(
                    "Return Purchase Invoices cannot be linked as expenses."
                )

            eligible_amount = 0

            for row in accounting_doc.items:
                is_stock_item = frappe.db.get_value(
                    "Item",
                    row.item_code,
                    "is_stock_item"
                )

                account_root_type = frappe.db.get_value(
                    "Account",
                    row.expense_account,
                    "root_type"
                ) if row.expense_account else None

                if not is_stock_item and account_root_type == "Expense":
                    eligible_amount += flt(
                        row.base_net_amount or row.net_amount or row.amount
                    )
                        # Include tax and charge rows posted to Expense accounts.
            for tax in accounting_doc.taxes:
                if tax.category != "Total":
                    continue

                if not tax.account_head:
                    continue

                account_root_type = frappe.db.get_value(
                    "Account",
                    tax.account_head,
                    "root_type"
                )

                if account_root_type != "Expense":
                    continue

                tax_amount = flt(
                    tax.base_tax_amount or tax.tax_amount
                )

                if tax.add_deduct_tax == "Add":
                    eligible_amount += tax_amount

                elif tax.add_deduct_tax == "Deduct":
                    eligible_amount -= tax_amount
            return eligible_amount

        if self.custom_accounting_document_type == "Journal Entry":
            eligible_amount = 0

            for row in accounting_doc.accounts:
                if flt(row.debit) <= 0:
                    continue

                account_root_type = frappe.db.get_value(
                    "Account",
                    row.account,
                    "root_type"
                )

                if account_root_type == "Expense":
                    eligible_amount += flt(row.debit)

            return eligible_amount

        return 0