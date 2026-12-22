from unittest.mock import patch

from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_worker_payroll_detail.agritrace_worker_payroll_detail import execute

MODULE = "agritrace_tz.agritrace_tz.report.agritrace_worker_payroll_detail.agritrace_worker_payroll_detail"


class TestWorkerPayrollDetail(UnitTestCase):
    def test_payroll_rows_remain_unallocated_and_unknown_payment_stays_unknown(self):
        records = [{"employee": "E1", "farm": "Farm 1", "amount_owed": 100,
                    "amount_paid": None, "outstanding": None}]
        with patch(f"{MODULE}.get_payroll_records", return_value=(records, "Payroll")) as get_records:
            columns, rows, message = execute({"company": "C1", "payment_type": "Daily"})
        self.assertEqual(get_records.call_args.args[0].company, "C1")
        self.assertIsNone(rows[0]["outstanding"])
        self.assertIn("not evidence", message)
        self.assertTrue(any("Not Cost Attribution" in col["label"] for col in columns))
