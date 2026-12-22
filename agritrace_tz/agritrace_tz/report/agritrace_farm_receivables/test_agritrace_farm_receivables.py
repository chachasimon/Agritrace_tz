from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.farm_party_balances import build_rows, execute

MODULE = "agritrace_tz.agritrace_tz.report.farm_party_balances"


class TestFarmPartyBalances(UnitTestCase):
    def test_partial_settlement_and_credit_are_not_double_counted(self):
        invoice = frappe._dict(name="INV-1", customer="C1", custom_farmer="F1", custom_farm="Farm 1",
                              posting_date="2026-01-01", due_date="2026-02-01")
        balances = [
            frappe._dict(voucher_type="Sales Invoice", voucher_no="INV-1", party="C1",
                         invoiced=100, paid=30, credit_note=10, outstanding=60),
            frappe._dict(voucher_type="Payment Entry", voucher_no="PAY-1", party="C1",
                         invoiced=0, paid=30, credit_note=0, outstanding=-30),
        ]
        rows = build_rows({"INV-1": invoice}, balances, "Sales Invoice", "customer", "TZS")
        self.assertEqual((rows[0]["invoiced"], rows[0]["paid"], rows[0]["credit_note"], rows[0]["outstanding"]), (100, 30, 10, 60))
        self.assertEqual(rows[0]["status"], "Partially settled")

    def test_missing_ledger_and_mismatched_party_remain_unknown(self):
        invoice = frappe._dict(name="INV-1", supplier="S1", custom_farmer="F1", custom_farm="Farm 1",
                              posting_date="2026-01-01", due_date="2026-02-01")
        balance = frappe._dict(voucher_type="Purchase Invoice", voucher_no="INV-1", party="S2",
                               invoiced=100, paid=0, credit_note=0, outstanding=100)
        row = build_rows({"INV-1": invoice}, [balance], "Purchase Invoice", "supplier", "TZS")[0]
        self.assertIsNone(row["outstanding"])
        self.assertEqual(row["status"], "Accounting balance unavailable")

    def test_farmer_direct_execution_is_denied(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=False):
            with self.assertRaises(frappe.PermissionError):
                execute({"company": "C1", "to_date": "2026-12-21"}, "Receivable")

    def test_submitted_invoice_and_verified_farm_scope_are_required(self):
        good = frappe._dict(name="INV-1", customer="C1", custom_farmer="F1", custom_farm="Farm 1",
                            posting_date="2026-01-01", due_date="2026-02-01")
        forged = frappe._dict(name="INV-2", customer="C2", custom_farmer="F2", custom_farm="Farm 1",
                              posting_date="2026-01-01", due_date="2026-02-01")
        report = frappe._dict(voucher_balance={
            "one": frappe._dict(voucher_type="Sales Invoice", voucher_no="INV-1", party="C1",
                                invoiced=100, paid=25, credit_note=0, outstanding=75),
            "two": frappe._dict(voucher_type="Sales Invoice", voucher_no="INV-2", party="C2",
                                invoiced=100, paid=0, credit_note=0, outstanding=100),
        })
        report.run = lambda _args: None
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", return_value="TZS"),
            patch.object(frappe, "get_list", side_effect=[[good, forged], [frappe._dict(name="Farm 1", farmer="F1")]]) as get_list,
            patch(f"{MODULE}.ReceivablePayableReport", return_value=report),
        ):
            _, rows, _ = execute({"company": "C1", "to_date": "2026-12-21", "farmer": "F1"}, "Receivable")
        self.assertEqual([row["invoice"] for row in rows], ["INV-1"])
        self.assertEqual(get_list.call_args_list[0].kwargs["filters"]["docstatus"], 1)
        self.assertEqual(get_list.call_args_list[0].kwargs["filters"]["custom_farmer"], "F1")
