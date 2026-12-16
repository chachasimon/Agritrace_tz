from contextlib import ExitStack
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.farm_worker_payment_register.farm_worker_payment_register import (
    add_monthly_invoice_details,
    add_salary_payment_details,
    add_task_payment_details,
    get_columns,
    get_farmer_scope,
    get_task_rows,
)


class TestFarmWorkerPaymentRegister(UnitTestCase):
    def test_daily_filter_includes_only_legacy_task_settlements(self):
        with patch.object(frappe.db, "sql", return_value=[]) as sql:
            get_task_rows(frappe._dict(payment_type="Daily"), None)

        query = sql.call_args.args[0]
        self.assertIn("worker.payment_type = 'Daily'", query)
        self.assertIn("tabFarm Worker Payment Allocation", query)
        self.assertIn("tabPurchase Invoice Item", query)
        self.assertIn("task.work_date < %s", query)
        self.assertEqual(str(sql.call_args.args[1][0]), "2026-12-16")

    def test_currency_columns_use_the_report_currency(self):
        currency_columns = [
            column
            for column in get_columns()
            if column["fieldtype"] == "Currency"
        ]

        self.assertEqual(len(currency_columns), 5)
        self.assertTrue(
            all(column["options"] == "currency" for column in currency_columns)
        )

    def test_task_row_includes_legacy_payment_and_draft_invoice_balance(self):
        task = frappe._dict(
            assignment="ASSIGNMENT-1",
            farmer="Farmer-1",
            farm="Farm-1",
            worker="Worker-1",
            worker_name="Worker One",
            payment_type="Per Task",
            task_row="TASK-1",
            work_date="2026-12-01",
            activity="Planting",
            quantity=1,
            gross_amount=36000,
        )
        with patch.object(
            frappe.db,
            "sql",
            side_effect=[
                [
                    frappe._dict(
                        assignment="ASSIGNMENT-1",
                        task_row="TASK-1",
                        amount_paid=12000,
                        payment_refs="JE-1",
                    )
                ],
                [
                    frappe._dict(
                        assignment="ASSIGNMENT-1",
                        task_row="TASK-1",
                        invoice="PINV-1",
                        docstatus=0,
                        invoice_total=24000,
                        invoice_outstanding=24000,
                        task_amount=24000,
                    )
                ],
                [],
            ],
        ):
            rows = add_task_payment_details([task])

        self.assertEqual(rows[0]["amount_owed"], 36000)
        self.assertEqual(rows[0]["payment_type"], "Per Task (Legacy)")
        self.assertEqual(rows[0]["record_type"], "Legacy Per Task Settlement")
        self.assertEqual(rows[0]["amount_paid"], 12000)
        self.assertEqual(rows[0]["outstanding"], 24000)
        self.assertEqual(rows[0]["invoice_status"], "Draft")
        self.assertEqual(rows[0]["settlement_status"], "Partially Paid")
        self.assertEqual(rows[0]["payment_references"], "JE-1")

    def test_monthly_invoice_overlapping_payroll_slip_is_excluded_from_totals(self):
        invoice = frappe._dict(
            invoice="PINV-2",
            docstatus=1,
            custom_salary_month="2026-11-01",
            farmer="Farmer-1",
            farm="Farm-1",
            worker="Worker-1",
            currency="TZS",
            gross_amount=500000,
            amount_owed=500000,
            invoice_outstanding=0,
            worker_name="Worker One",
            payment_type="Monthly",
            custom_employee="EMP-1",
        )
        slip = frappe._dict(
            worker="Worker-1",
            payment_type="Monthly",
            start_date="2026-11-01",
        )
        with patch.object(frappe.db, "sql", return_value=[]):
            rows = add_monthly_invoice_details([invoice], [slip])

        self.assertIsNone(rows[0]["amount_owed"])
        self.assertIsNone(rows[0]["amount_paid"])
        self.assertIsNone(rows[0]["outstanding"])
        self.assertEqual(
            rows[0]["settlement_status"],
            "Possible duplicate - excluded from totals",
        )
        self.assertEqual(rows[0]["gross_amount"], 500000)

    def test_duplicate_monthly_supplier_invoices_are_excluded_from_totals(self):
        invoices = [
            frappe._dict(
                invoice=name,
                docstatus=0,
                custom_salary_month="2026-11-01",
                farmer="Farmer-1",
                farm="Farm-1",
                worker="Worker-1",
                currency="TZS",
                gross_amount=500000,
                amount_owed=500000,
                invoice_outstanding=500000,
                worker_name="Worker One",
                payment_type="Monthly",
                custom_employee=None,
            )
            for name in ("PINV-1", "PINV-2")
        ]
        invoices.append(
            frappe._dict(
                invoice="PINV-3",
                docstatus=0,
                custom_salary_month="2026-10-01",
                farmer="Farmer-1",
                farm="Farm-1",
                worker="Worker-1",
                currency="TZS",
                gross_amount=500000,
                amount_owed=500000,
                invoice_outstanding=500000,
                worker_name="Worker One",
                payment_type="Monthly",
                custom_employee=None,
            )
        )
        with patch.object(frappe.db, "sql", return_value=[]):
            rows = add_monthly_invoice_details(invoices, [])

        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row["amount_owed"] is None for row in rows[:2]))
        self.assertEqual(rows[2]["amount_owed"], 500000)
        self.assertTrue(
            all(
                row["settlement_status"]
                == "Possible duplicate - excluded from totals"
                for row in rows[:2]
            )
        )

    def test_payroll_batch_payment_is_allocated_to_matching_salary_slip(self):
        salary = frappe._dict(
            salary_slip="SAL-SLIP-1",
            payroll_entry="PAYROLL-1",
            employee="EMP-1",
            start_date="2026-12-01",
            end_date="2026-12-07",
            payroll_frequency="Weekly",
            slip_status="Submitted",
            worker="Worker-1",
            worker_name="Worker One",
            payment_type="Weekly",
            farmer="Farmer-1",
            farm="Farm-1",
            amount_owed=100000,
            gross_amount=100000,
            deductions=0,
        )
        payment = frappe._dict(
            payroll_entry="PAYROLL-1",
            party_type=None,
            party=None,
            journal_entry="JE-BANK-1",
            user_remark="Payment of salaries",
            amount_paid=100000,
        )
        adjustment = frappe._dict(
            adjustment="FWA-2026-00001",
            employee="EMP-1",
            period_start="2026-12-01",
            period_end="2026-12-07",
            reason="Approved unpaid absence",
        )
        with patch.object(
            frappe.db,
            "sql",
            side_effect=[[adjustment], [payment]],
        ):
            rows = add_salary_payment_details([salary])

        self.assertEqual(rows[0]["amount_paid"], 100000)
        self.assertEqual(rows[0]["outstanding"], 0)
        self.assertEqual(rows[0]["settlement_status"], "Paid")
        self.assertEqual(rows[0]["payment_references"], "JE-BANK-1")
        self.assertEqual(rows[0]["payroll_adjustment"], "FWA-2026-00001")
        self.assertEqual(rows[0]["adjustment_reason"], "Approved unpaid absence")

    def test_farmer_scope_rejects_another_farmer_filter(self):
        with ExitStack() as stack:
            stack.enter_context(
                patch.dict(frappe.session, {"user": "farmer@example.com"})
            )
            stack.enter_context(
                patch.object(frappe, "get_roles", return_value=["Farmer"])
            )
            stack.enter_context(
                patch.object(
                    frappe.db,
                    "get_value",
                    return_value="Farmer-1",
                )
            )
            with self.assertRaises(frappe.ValidationError):
                get_farmer_scope(frappe._dict(farmer="Farmer-2"))
