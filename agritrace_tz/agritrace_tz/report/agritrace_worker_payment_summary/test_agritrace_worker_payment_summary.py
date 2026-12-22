from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_worker_payment_summary.agritrace_worker_payment_summary import (
    execute,
    summarize,
    validate_source_permissions,
)

MODULE = "agritrace_tz.agritrace_tz.report.agritrace_worker_payment_summary.agritrace_worker_payment_summary"


class TestWorkerPaymentSummary(UnitTestCase):
    def test_groups_known_currencies_and_never_sums_unknown_wages(self):
        base = {"farmer": "F1", "worker": "W1", "worker_name": "Worker"}
        records = [
            {**base, "currency": "TZS", "gross_amount": 100, "deductions": 10, "amount_owed": 90, "amount_paid": 40, "outstanding": 50},
            {**base, "currency": "TZS", "gross_amount": 50, "deductions": 0, "amount_owed": 50, "amount_paid": None, "outstanding": None},
            {**base, "currency": "USD", "gross_amount": 5, "deductions": 0, "amount_owed": 5, "amount_paid": 5, "outstanding": 0},
            {**base, "currency": None, "gross_amount": 10, "amount_owed": 10},
            {**base, "currency": None, "gross_amount": 20, "amount_owed": 20},
            {**base, "currency": "TZS", "gross_amount": 500, "amount_owed": None},
        ]
        rows = summarize(records, frappe._dict())
        by_currency = {row["currency"]: row for row in rows}
        self.assertEqual(by_currency["TZS"]["owed"], 140)
        self.assertIsNone(by_currency["TZS"]["paid"])
        self.assertIsNone(by_currency["TZS"]["outstanding"])
        self.assertEqual(by_currency["USD"]["owed"], 5)
        self.assertEqual(by_currency[None]["unknown_currency_records"], 2)
        self.assertIsNone(by_currency[None]["owed"])
        outstanding = summarize(records, frappe._dict(outstanding_only=1))
        self.assertEqual({row["currency"] for row in outstanding}, {"TZS", None})

    def test_farmer_direct_access_is_rejected(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                execute()

    def test_summary_requests_payroll_only_for_each_frequency(self):
        for frequency in ("Daily", "Weekly", "Monthly"):
            record = {
                "worker": "W1", "farmer": "F1", "worker_name": "Worker",
                "source_record": f"SLIP-{frequency}", "currency": "TZS",
                "gross_amount": 100, "deductions": 10, "amount_owed": 90,
                "amount_paid": 40, "outstanding": 50,
            }
            with (
                self.subTest(frequency=frequency),
                patch(f"{MODULE}.is_privileged_user", return_value=True),
                patch.object(frappe, "has_permission", return_value=True),
                patch(f"{MODULE}.payment_register", return_value=([], [record], "Payroll")) as register,
                patch(f"{MODULE}.validate_source_permissions") as validate,
            ):
                result = execute({"payment_type": frequency, "outstanding_only": 1})
                self.assertEqual(result[1][0]["outstanding"], 50)
                self.assertTrue(register.call_args.kwargs["payroll_only"])
                validate.assert_called_once_with([record])

    def test_inaccessible_salary_slip_is_rejected(self):
        records = [{"worker": "W1", "source_record": "SLIP-1", "source_company": "C1"}]
        with patch.object(frappe, "get_list", side_effect=[["W1"], []]):
            with self.assertRaises(frappe.PermissionError):
                validate_source_permissions(records)

    def test_duplicate_employee_links_are_rejected(self):
        records = [
            {"worker": "W1", "source_record": "SLIP-1", "source_company": "C1"},
            {"worker": "W2", "source_record": "SLIP-1", "source_company": "C1"},
        ]
        with patch.object(frappe, "get_list", side_effect=[["W1", "W2"], ["SLIP-1"], ["C1"]]):
            with self.assertRaises(frappe.ValidationError):
                validate_source_permissions(records)

    def test_inaccessible_payroll_journal_is_rejected(self):
        records = [{"worker": "W1", "source_record": "SLIP-1", "source_company": "C1", "payment_references": "JE-1"}]
        with patch.object(frappe, "get_list", side_effect=[["W1"], ["SLIP-1"], ["C1"], []]):
            with self.assertRaises(frappe.PermissionError):
                validate_source_permissions(records)
