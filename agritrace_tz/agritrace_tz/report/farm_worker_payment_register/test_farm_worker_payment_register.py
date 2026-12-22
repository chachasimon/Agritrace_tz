from contextlib import ExitStack
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.farm_worker_payment_register.farm_worker_payment_register import (
    add_monthly_invoice_details,
    add_salary_payment_details,
    add_task_payment_details,
    execute,
    get_columns,
    get_data,
    get_farmer_scope,
    get_salary_slip_rows,
    get_task_rows,
)

MODULE = "agritrace_tz.agritrace_tz.report.farm_worker_payment_register.farm_worker_payment_register"


class TestFarmWorkerPaymentRegister(UnitTestCase):
    def test_invalid_date_range_is_rejected(self):
        with self.assertRaises(frappe.ValidationError):
            execute({"from_date": "2026-02-01", "to_date": "2026-01-01"})

    def test_payroll_only_does_not_query_historical_settlements(self):
        with (
            patch(f"{MODULE}.get_task_rows") as tasks,
            patch(f"{MODULE}.get_monthly_invoice_rows") as invoices,
            patch(f"{MODULE}.get_salary_slip_rows", return_value=[]),
        ):
            self.assertEqual(get_data(frappe._dict(), payroll_only=True), [])
            tasks.assert_not_called()
            invoices.assert_not_called()

    def test_payroll_frequency_uses_salary_slip_not_current_worker_frequency(self):
        with patch.object(frappe.db, "sql", return_value=[]) as sql:
            get_salary_slip_rows(frappe._dict(payment_type="Daily"), None)
        query = sql.call_args.args[0]
        self.assertIn("salary_slip.payroll_frequency AS payment_type", query)
        self.assertIn("salary_slip.payroll_frequency = %s", query)

    def test_salary_slip_without_payroll_entry_has_unknown_payment(self):
        salary = frappe._dict(
            salary_slip="SLIP-1", payroll_entry=None, employee="EMP-1",
            start_date="2026-12-01", end_date="2026-12-01", payroll_frequency="Daily",
            slip_status="Submitted", worker="W1", worker_name="Worker",
            payment_type="Daily", farmer="F1", farm="Farm-1", company="C1",
            base_currency="TZS", gross_amount=100, deductions=10, amount_owed=90,
            working_days=1, payment_days=1, absent_days=0, leave_without_pay=0,
        )
        with patch.object(frappe.db, "sql", return_value=[]):
            row = add_salary_payment_details([salary])[0]
        self.assertIsNone(row["amount_paid"])
        self.assertIsNone(row["outstanding"])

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

    def test_task_currency_and_settlement_remain_unknown(self):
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
        self.assertIsNone(rows[0]["currency"])
        self.assertIsNone(rows[0]["amount_paid"])
        self.assertIsNone(rows[0]["outstanding"])
        self.assertEqual(rows[0]["invoice_status"], "Draft")
        self.assertEqual(rows[0]["settlement_status"], "Currency unverified")
        self.assertEqual(rows[0]["payment_references"], "JE-1")

    def test_partial_legacy_invoice_is_not_allocated_proportionally(self):
        task = frappe._dict(
            assignment="ASSIGNMENT-1",
            farmer="Farmer-1",
            farm="Farm-1",
            worker="Worker-1",
            payment_type="Per Task",
            task_row="TASK-1",
            work_date="2026-12-01",
            activity="Planting",
            quantity=1,
            gross_amount=100,
        )
        invoice = frappe._dict(
            assignment="ASSIGNMENT-1",
            task_row="TASK-1",
            invoice="PINV-1",
            docstatus=1,
            invoice_total=200,
            invoice_outstanding=100,
            task_amount=100,
        )
        with patch.object(frappe.db, "sql", side_effect=[[], [invoice], []]):
            rows = add_task_payment_details([task])

        self.assertEqual(rows[0]["amount_owed"], 100)
        self.assertIsNone(rows[0]["amount_paid"])
        self.assertIsNone(rows[0]["outstanding"])
        self.assertEqual(rows[0]["settlement_status"], "Currency unverified")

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
            company="C1",
            base_currency="TZS",
        )
        payment = frappe._dict(
            payroll_entry="PAYROLL-1",
            party_type=None,
            party=None,
            journal_entry="JE-BANK-1",
            user_remark="Payment of salaries",
            amount_paid=100000,
            company="C1",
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
            side_effect=[
                [adjustment],
                [payment],
                [frappe._dict(
                    payroll_entry="PAYROLL-1",
                    employee="EMP-1",
                    status="Submitted",
                    slip_count=1,
                )],
            ],
        ):
            rows = add_salary_payment_details([salary])

        self.assertEqual(rows[0]["amount_paid"], 100000)
        self.assertEqual(rows[0]["outstanding"], 0)
        self.assertEqual(rows[0]["settlement_status"], "Paid")
        self.assertEqual(rows[0]["payment_references"], "JE-BANK-1")
        self.assertEqual(rows[0]["payroll_adjustment"], "FWA-2026-00001")
        self.assertEqual(rows[0]["adjustment_reason"], "Approved unpaid absence")

    def test_shared_batch_payment_remains_unknown_after_farmer_filter(self):
        salary = frappe._dict(
            salary_slip="SAL-SLIP-1",
            payroll_entry="PAYROLL-1",
            employee="EMP-1",
            start_date="2026-12-01",
            end_date="2026-12-07",
            slip_status="Submitted",
            worker="Worker-1",
            worker_name="Worker One",
            payment_type="Weekly",
            farmer="Farmer-1",
            farm="Farm-1",
            amount_owed=100000,
            gross_amount=100000,
            deductions=0,
            company="C1",
            base_currency="TZS",
        )
        payment = frappe._dict(
            payroll_entry="PAYROLL-1",
            party_type=None,
            party=None,
            journal_entry="JE-BANK-1",
            amount_paid=150000,
            company="C1",
        )
        counts = [
            frappe._dict(payroll_entry="PAYROLL-1", employee="EMP-1", status="Submitted", slip_count=1),
            frappe._dict(payroll_entry="PAYROLL-1", employee="EMP-2", status="Withheld", slip_count=1),
        ]
        with patch.object(frappe.db, "sql", side_effect=[[], [payment], counts]):
            rows = add_salary_payment_details([salary])

        self.assertEqual(rows[0]["amount_owed"], 100000)
        self.assertIsNone(rows[0]["amount_paid"])
        self.assertIsNone(rows[0]["outstanding"])
        self.assertEqual(rows[0]["settlement_status"], "Payment allocation unknown")
        self.assertEqual(rows[0]["payment_references"], "")

    def test_employee_payment_shared_by_multiple_slips_is_unknown(self):
        salary = frappe._dict(
            salary_slip="SAL-SLIP-1",
            payroll_entry="PAYROLL-1",
            employee="EMP-1",
            start_date="2026-12-01",
            end_date="2026-12-07",
            slip_status="Submitted",
            amount_owed=100000,
            gross_amount=100000,
            deductions=0,
            company="C1",
            base_currency="TZS",
        )
        payment = frappe._dict(
            payroll_entry="PAYROLL-1",
            party_type="Employee",
            party="EMP-1",
            journal_entry="JE-BANK-1",
            amount_paid=100000,
            company="C1",
        )
        counts = [frappe._dict(
            payroll_entry="PAYROLL-1",
            employee="EMP-1",
            status="Submitted",
            slip_count=2,
        )]
        with patch.object(frappe.db, "sql", side_effect=[[], [payment], counts]):
            rows = add_salary_payment_details([salary])

        self.assertIsNone(rows[0]["amount_paid"])
        self.assertIsNone(rows[0]["outstanding"])
        self.assertEqual(rows[0]["settlement_status"], "Payment allocation unknown")

    def test_employee_payment_for_single_slip_is_applied(self):
        salary = frappe._dict(
            salary_slip="SAL-SLIP-1",
            payroll_entry="PAYROLL-1",
            employee="EMP-1",
            start_date="2026-12-01",
            end_date="2026-12-07",
            slip_status="Submitted",
            amount_owed=100000,
            gross_amount=100000,
            deductions=0,
            company="C1",
            base_currency="TZS",
        )
        payment = frappe._dict(
            payroll_entry="PAYROLL-1",
            party_type="Employee",
            party="EMP-1",
            journal_entry="JE-BANK-1",
            amount_paid=40000,
            company="C1",
        )
        counts = [frappe._dict(
            payroll_entry="PAYROLL-1",
            employee="EMP-1",
            status="Submitted",
            slip_count=1,
        )]
        with patch.object(frappe.db, "sql", side_effect=[[], [payment], counts]):
            rows = add_salary_payment_details([salary])

        self.assertEqual(rows[0]["amount_paid"], 40000)
        self.assertEqual(rows[0]["outstanding"], 60000)
        self.assertEqual(rows[0]["settlement_status"], "Partially Paid")

    def test_employee_payment_entry_makes_slip_settlement_unknown(self):
        salary = frappe._dict(
            salary_slip="SAL-SLIP-1", payroll_entry="PAYROLL-1", employee="EMP-1",
            slip_status="Submitted", amount_owed=100000, gross_amount=100000,
            deductions=0, company="C1", base_currency="TZS",
            employee_payment_entry_exists=1,
        )
        counts = [frappe._dict(
            payroll_entry="PAYROLL-1", employee="EMP-1", status="Submitted", slip_count=1,
        )]
        with patch.object(frappe.db, "sql", side_effect=[[], [], counts]):
            row = add_salary_payment_details([salary])[0]
        self.assertIsNone(row["amount_paid"])
        self.assertIsNone(row["outstanding"])
        self.assertEqual(row["settlement_status"], "Payment allocation unknown")

    def test_unknown_payments_mark_report_totals_incomplete(self):
        rows = [
            {"currency": "TZS", "gross_amount": 100, "amount_owed": 100, "amount_paid": None, "outstanding": None},
            {"currency": "TZS", "gross_amount": 50, "amount_owed": 50, "amount_paid": 20, "outstanding": 30},
        ]
        with (
            patch(
                "agritrace_tz.agritrace_tz.report.farm_worker_payment_register.farm_worker_payment_register.get_farmer_scope",
                return_value=None,
            ),
            patch(
                "agritrace_tz.agritrace_tz.report.farm_worker_payment_register.farm_worker_payment_register.get_data",
                return_value=rows,
            ),
        ):
            _, _, message, _, summary = execute()

        self.assertIn("unknown", message)
        self.assertIn("current Farm", message)
        self.assertIn("separated by source Company currency", message)
        self.assertEqual(summary[2]["value"], 150)
        self.assertEqual(summary[3]["label"], "Known Paid (Incomplete) (TZS)")
        self.assertEqual(summary[3]["value"], 20)
        self.assertEqual(summary[4]["label"], "Known Outstanding (Incomplete) (TZS)")
        self.assertEqual(summary[4]["value"], 30)

    def test_totals_separate_currencies_and_exclude_unknown_currency(self):
        rows = [
            {"currency": "TZS", "gross_amount": 100, "amount_owed": 100, "amount_paid": 40, "outstanding": 60},
            {"currency": "USD", "gross_amount": 5, "amount_owed": 5, "amount_paid": 0, "outstanding": 5},
            {"currency": None, "gross_amount": 50, "amount_owed": 50, "amount_paid": None, "outstanding": None},
        ]
        with (
            patch("agritrace_tz.agritrace_tz.report.farm_worker_payment_register.farm_worker_payment_register.get_farmer_scope", return_value=None),
            patch("agritrace_tz.agritrace_tz.report.farm_worker_payment_register.farm_worker_payment_register.get_data", return_value=rows),
        ):
            _, result, message, _, summary = execute()
        self.assertIn("unknown currency", message)
        self.assertEqual(result[2]["currency_label"], "Unknown")
        owed = {item["currency"]: item["value"] for item in summary if item["label"].startswith("Total Owed")}
        self.assertEqual(owed, {"TZS": 100, "USD": 5})
        self.assertTrue(all("known currency only" in item["label"] for item in summary))

    def test_payment_from_another_company_is_not_allocated_to_salary_slip(self):
        salary = frappe._dict(
            salary_slip="SAL-1", payroll_entry="PAY-1", employee="EMP-1",
            company="C1", base_currency="TZS", start_date="2026-01-01",
            end_date="2026-01-31", amount_owed=100, gross_amount=100, deductions=0,
        )
        payment = frappe._dict(
            payroll_entry="PAY-1", party_type="Employee", party="EMP-1",
            journal_entry="JE-1", company="C2", amount_paid=50,
        )
        counts = [frappe._dict(payroll_entry="PAY-1", employee="EMP-1", slip_count=1)]
        with patch.object(frappe.db, "sql", side_effect=[[], [payment], counts]):
            row = add_salary_payment_details([salary])[0]
        self.assertIsNone(row["amount_paid"])
        self.assertIsNone(row["outstanding"])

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
