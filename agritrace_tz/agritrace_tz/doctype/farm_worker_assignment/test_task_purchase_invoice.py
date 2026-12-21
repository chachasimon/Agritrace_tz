from contextlib import ExitStack
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.farm_worker_payment import (
    get_assignment_payment_totals,
    validate_task_purchase_invoice,
)
from agritrace_tz.agritrace_tz.payment_entry import (
    validate_farmer_salary_payment,
)


class TestTaskPurchaseInvoice(UnitTestCase):
    def setUp(self):
        self.task = frappe._dict(
            name="TASK-ROW-1",
            completion_status="Complete",
            work_date="2026-12-15",
            wages=25000,
        )
        self.assignment = frappe._dict(
            name="ASSIGNMENT-1",
            status="Active",
            worker="Worker-1",
            farmer="Farmer-1",
            farm="Farm-1",
            custom_farm_worker_task=[self.task],
        )
        self.invoice = frappe._dict(
            name="PINV-1",
            custom_farm_worker_assignment="ASSIGNMENT-1",
            custom_farm_worker="Worker-1",
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            custom_salary_month=None,
            supplier="Supplier-1",
            items=[
                frappe._dict(
                    custom_farm_worker_assignment="ASSIGNMENT-1",
                    custom_farm_worker_task_row="TASK-ROW-1",
                    item_code="FARM-LABOUR-PER-TASK",
                    qty=1,
                    rate=25000,
                )
            ],
        )

    def validate_with_mocks(self, invoiced_rows=None, paid_rows=None):
        patches = (
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(frappe, "get_doc", return_value=self.assignment),
            patch(
                "agritrace_tz.agritrace_tz.farm_worker_payment.get_task_invoice_worker",
                return_value=frappe._dict(supplier="Supplier-1"),
            ),
            patch(
                "agritrace_tz.agritrace_tz.farm_worker_payment.get_invoiced_task_row_names",
                return_value=set(invoiced_rows or ()),
            ),
            patch(
                "agritrace_tz.agritrace_tz.farm_worker_payment.get_assignment_payment_totals",
                return_value=paid_rows or [],
            ),
        )
        return patches

    def test_completed_task_invoice_matches_exact_unpaid_balance(self):
        with ExitStack() as stack:
            for mock in self.validate_with_mocks():
                stack.enter_context(mock)
            validate_task_purchase_invoice(self.invoice)

    def test_post_retirement_task_cannot_be_invoiced(self):
        self.task.work_date = "2026-12-16"
        with ExitStack() as stack:
            for mock in self.validate_with_mocks():
                stack.enter_context(mock)
            with self.assertRaises(frappe.ValidationError):
                validate_task_purchase_invoice(self.invoice)


    def test_duplicate_active_invoice_for_task_is_rejected(self):
        with ExitStack() as stack:
            for mock in self.validate_with_mocks(
                invoiced_rows={"TASK-ROW-1"}
            ):
                stack.enter_context(mock)
            with self.assertRaises(frappe.ValidationError):
                validate_task_purchase_invoice(self.invoice)

    def test_invoice_cannot_exceed_unpaid_task_balance(self):
        self.invoice["items"][0].rate = 26000
        with ExitStack() as stack:
            for mock in self.validate_with_mocks():
                stack.enter_context(mock)
            with self.assertRaises(frappe.ValidationError):
                validate_task_purchase_invoice(self.invoice)

    def test_legacy_journal_payment_reduces_invoice_amount(self):
        self.invoice["items"][0].rate = 20000
        mocks = self.validate_with_mocks(
            paid_rows=[
                frappe._dict(task_row_name="TASK-ROW-1", amount_paid=5000)
            ]
        )
        with ExitStack() as stack:
            for mock in mocks:
                stack.enter_context(mock)
            validate_task_purchase_invoice(self.invoice)

    def test_partial_invoice_payment_is_allocated_to_task(self):
        with patch.object(
            frappe.db,
            "sql",
            side_effect=[
                [frappe._dict(task_row_name="TASK-ROW-1", amount_paid=5000)],
                [
                    frappe._dict(
                        task_row_name="TASK-ROW-1",
                        task_amount=20000,
                        invoice_total=22000,
                        invoice_outstanding=11000,
                    )
                ],
            ],
        ):
            payment_totals = get_assignment_payment_totals("ASSIGNMENT-1")

        self.assertEqual(payment_totals[0].amount_paid, 15000)


class TestFarmerTaskInvoicePayment(UnitTestCase):
    def setUp(self):
        self.doc = frappe._dict(
            payment_type="Pay",
            party_type="Supplier",
            party="Supplier-1",
            custom_farmer=None,
            custom_farm=None,
            references=[
                frappe._dict(
                    reference_doctype="Purchase Invoice",
                    reference_name="PINV-1",
                )
            ],
        )

    def mocked_payment_route(self, worker_employee=None):
        return (
            patch.dict(frappe.session, {"user": "farmer@example.com"}),
            patch.object(frappe, "get_roles", return_value=["Farmer"]),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=[
                    "Farmer-1",
                    frappe._dict(
                        docstatus=1,
                        supplier="Supplier-1",
                        custom_farmer="Farmer-1",
                        custom_farm="Farm-1",
                        custom_farm_worker="Worker-1",
                        custom_salary_month=None,
                        custom_farm_worker_assignment="ASSIGNMENT-1",
                    ),
                    frappe._dict(
                        farmer="Farmer-1",
                        supplier="Supplier-1",
                        payment_type="Per Task",
                        custom_employee=worker_employee,
                    ),
                    frappe._dict(
                        worker="Worker-1",
                        farmer="Farmer-1",
                        farm="Farm-1",
                    ),
                    "Farmer-1",
                ],
            ),
        )

    def test_farmer_can_pay_submitted_task_invoice(self):
        with ExitStack() as stack:
            for mock in self.mocked_payment_route():
                stack.enter_context(mock)

            validate_farmer_salary_payment(self.doc)

        self.assertEqual(self.doc.custom_farmer, "Farmer-1")
        self.assertEqual(self.doc.custom_farm, "Farm-1")

    def test_farmer_cannot_pay_task_invoice_for_payroll_employee(self):
        with ExitStack() as stack:
            for mock in self.mocked_payment_route(
                worker_employee="EMP-1"
            ):
                stack.enter_context(mock)

            with self.assertRaises(frappe.ValidationError):
                validate_farmer_salary_payment(self.doc)

    def test_farmer_cannot_pay_a_monthly_worker_purchase_invoice(self):
        monthly_invoice = frappe._dict(
            docstatus=1,
            supplier="Supplier-1",
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            custom_farm_worker="Worker-1",
            custom_salary_month="2026-12-01",
            custom_farm_worker_assignment=None,
        )

        with (
            patch.dict(frappe.session, {"user": "farmer@example.com"}),
            patch.object(frappe, "get_roles", return_value=["Farmer"]),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=["Farmer-1", monthly_invoice],
            ),
            self.assertRaisesRegex(
                frappe.ValidationError,
                "not an eligible Farm Worker settlement invoice",
            ),
        ):
            validate_farmer_salary_payment(self.doc)
