from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_invoice_ledger_summary.agritrace_invoice_ledger_summary import (
    execute,
    get_data,
)


class TestInvoiceLedgerSummary(UnitTestCase):
    def setUp(self):
        self.filters = frappe._dict(
            company="Company-1",
            farmer="Farmer-1",
            from_date="2026-01-01",
            to_date="2026-12-31",
        )

    def test_income_expenses_and_returns_use_ledger_entries_once(self):
        sale = frappe._dict(name="SI-1", custom_farmer="Farmer-1", custom_farm="Farm-1")
        purchase = frappe._dict(name="PI-1", custom_farmer="Farmer-1", custom_farm="Farm-1")
        invalid = frappe._dict(name="SI-2", custom_farmer="Farmer-1", custom_farm="Farm-2")
        farms = [
            frappe._dict(name="Farm-1", farmer="Farmer-1"),
            frappe._dict(name="Farm-2", farmer="Farmer-2"),
        ]
        sales_entries = [
            frappe._dict(voucher_no="SI-1", root_type="Income", debit=20, credit=120),
            frappe._dict(voucher_no="SI-1", root_type="Expense", debit=30, credit=0),
        ]
        purchase_entries = [
            frappe._dict(voucher_no="PI-1", root_type="Expense", debit=50, credit=5),
        ]
        with (
            patch.object(frappe, "get_list", side_effect=[[sale, invalid], [purchase], farms]) as get_list,
            patch.object(frappe.db, "sql", side_effect=[sales_entries, purchase_entries]) as sql,
        ):
            rows = get_data(self.filters, "TZS")

        self.assertEqual(rows, [{
            "farmer": "Farmer-1",
            "farm": "Farm-1",
            "income": 100,
            "expense": 75,
            "currency": "TZS",
        }])
        self.assertEqual(get_list.call_args_list[0].kwargs["filters"]["docstatus"], 1)
        self.assertEqual(sql.call_args_list[0].args[1]["names"], ("SI-1",))
        self.assertIn("gl.is_cancelled = 0", sql.call_args_list[0].args[0])

    def test_no_accessible_invoices_does_not_query_ledger(self):
        with (
            patch.object(frappe, "get_list", side_effect=[[], []]),
            patch.object(frappe.db, "sql") as sql,
        ):
            self.assertEqual(get_data(self.filters, "TZS"), [])
        sql.assert_not_called()

    def test_farmer_cannot_select_another_farmer(self):
        self.filters.farmer = "Farmer-2"
        with (
            patch.dict(frappe.session, {"user": "farmer@example.com"}),
            patch(
                "agritrace_tz.agritrace_tz.report.agritrace_invoice_ledger_summary.agritrace_invoice_ledger_summary.is_privileged_user",
                return_value=False,
            ),
            patch.object(frappe, "get_roles", return_value=["Farmer"]),
            patch(
                "agritrace_tz.agritrace_tz.report.agritrace_invoice_ledger_summary.agritrace_invoice_ledger_summary.get_linked_farmer",
                return_value="Farmer-1",
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            execute(self.filters)

    def test_unrelated_user_is_rejected(self):
        with (
            patch.dict(frappe.session, {"user": "other@example.com"}),
            patch(
                "agritrace_tz.agritrace_tz.report.agritrace_invoice_ledger_summary.agritrace_invoice_ledger_summary.is_privileged_user",
                return_value=False,
            ),
            patch.object(frappe, "get_roles", return_value=[]),
            self.assertRaises(frappe.ValidationError),
        ):
            execute(self.filters)
