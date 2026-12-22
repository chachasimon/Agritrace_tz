from unittest.mock import Mock, patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation.agritrace_farm_ledger_allocation import (
    execute,
    get_accessible_vouchers,
    get_data,
    voucher_conflicts,
)

MODULE = (
    "agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation."
    "agritrace_farm_ledger_allocation"
)


class TestFarmLedgerAllocation(UnitTestCase):
    def setUp(self):
        self.filters = frappe._dict(
            company="Company-1", from_date="2026-01-01", to_date="2026-12-31"
        )
        self.accounts = [
            frappe._dict(name="Sales", root_type="Income"),
            frappe._dict(name="Wages", root_type="Expense"),
        ]
        self.mapping = frappe._dict(
            name="MAP-1", cost_center="CC-1", farm="Farm-1",
            valid_from="2026-02-01", valid_to="2026-11-30",
        )
        self.farms = [frappe._dict(name="Farm-1", farmer="Farmer-1")]

    def test_income_expense_and_returns_are_allocated_once_and_conflicts_are_unallocated(self):
        entries = [
            frappe._dict(name="G1", posting_date="2026-02-01", account="Sales", cost_center="CC-1", voucher_type="Sales Invoice", voucher_no="SI-1", debit=0, credit=100),
            frappe._dict(name="G2", posting_date="2026-11-30", account="Sales", cost_center="CC-1", voucher_type="Sales Invoice", voucher_no="SI-1", debit=20, credit=0),
            frappe._dict(name="G3", posting_date="2026-03-01", account="Wages", cost_center="CC-1", voucher_type="Journal Entry", voucher_no="JE-1", debit=50, credit=5),
            frappe._dict(name="G4", posting_date="2026-01-01", account="Wages", cost_center="CC-1", voucher_type="Journal Entry", voucher_no="JE-1", debit=10, credit=0),
            frappe._dict(name="G5", posting_date="2026-04-01", account="Wages", cost_center="CC-1", voucher_type="Journal Entry", voucher_no="JE-2", debit=15, credit=0),
            frappe._dict(name="G6", posting_date="2026-04-01", account="Wages", cost_center="CC-1", voucher_type="Journal Entry", voucher_no="JE-HIDDEN", debit=5, credit=0),
        ]
        vouchers = {
            ("Sales Invoice", "SI-1"): frappe._dict(custom_farm="Farm-1", custom_farmer="Farmer-1"),
            ("Journal Entry", "JE-1"): frappe._dict(),
            ("Journal Entry", "JE-2"): frappe._dict(custom_farm="Farm-2"),
        }
        with (
            patch.object(frappe, "get_list", side_effect=[self.accounts, entries, [self.mapping], self.farms]) as get_list,
            patch(f"{MODULE}.get_accessible_vouchers", return_value=vouchers),
        ):
            rows = get_data(self.filters, "TZS")

        by_allocation = {row["allocation"]: row for row in rows}
        self.assertEqual(by_allocation["Mapped"]["income"], 80)
        self.assertEqual(by_allocation["Mapped"]["expense"], 45)
        self.assertEqual(by_allocation["Unallocated - no mapping"]["expense"], 10)
        self.assertEqual(by_allocation["Unallocated - ownership unverified"]["expense"], 20)
        gl_filters = get_list.call_args_list[1].kwargs["filters"]
        self.assertTrue(get_list.call_args_list[1].kwargs["distinct"])
        self.assertEqual(gl_filters["docstatus"], 1)
        self.assertEqual(gl_filters["is_cancelled"], 0)
        self.assertEqual(gl_filters["voucher_type"], ["not in", ["Payment Entry", "Period Closing Voucher"]])

    def test_farm_filter_omits_unallocated_amounts(self):
        self.filters.farm = "Farm-1"
        entries = [
            frappe._dict(name="G1", posting_date="2026-03-01", account="Sales", cost_center="CC-1", voucher_type="Sales Invoice", voucher_no="SI-1", debit=0, credit=100),
            frappe._dict(name="G2", posting_date="2026-01-01", account="Wages", cost_center="CC-1", voucher_type="Journal Entry", voucher_no="JE-1", debit=10, credit=0),
        ]
        with (
            patch.object(frappe, "get_list", side_effect=[self.accounts, entries, [self.mapping], self.farms]),
            patch(f"{MODULE}.get_accessible_vouchers", return_value={("Sales Invoice", "SI-1"): frappe._dict()}),
        ):
            rows = get_data(self.filters, "TZS")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["farm"], "Farm-1")

    def test_monthly_grouping_keeps_ledger_periods_separate(self):
        entries = [
            frappe._dict(name="G1", posting_date="2026-03-01", account="Sales", cost_center="CC-1", voucher_type="Sales Invoice", voucher_no="SI-1", debit=0, credit=100),
            frappe._dict(name="G2", posting_date="2026-04-01", account="Wages", cost_center="CC-1", voucher_type="Journal Entry", voucher_no="JE-1", debit=30, credit=0),
        ]
        with (
            patch.object(frappe, "get_list", side_effect=[self.accounts, entries, [self.mapping], self.farms]),
            patch(f"{MODULE}.get_accessible_vouchers", return_value={
                ("Sales Invoice", "SI-1"): frappe._dict(),
                ("Journal Entry", "JE-1"): frappe._dict(),
            }),
        ):
            rows = get_data(self.filters, "TZS", group_by_month=True)
        by_month = {row["month"]: row for row in rows}
        self.assertEqual(by_month["2026-03"]["income"], 100)
        self.assertEqual(by_month["2026-03"]["expense"], 0)
        self.assertEqual(by_month["2026-04"]["income"], 0)
        self.assertEqual(by_month["2026-04"]["expense"], 30)

    def test_overlapping_mappings_fail_instead_of_double_counting(self):
        entries = [frappe._dict(
            name="G1", posting_date="2026-03-01", account="Sales", cost_center="CC-1",
            voucher_type="Sales Invoice", voucher_no="SI-1", debit=0, credit=100,
        )]
        with (
            patch.object(frappe, "get_list", side_effect=[self.accounts, entries, [self.mapping, self.mapping], self.farms]),
            patch(f"{MODULE}.get_accessible_vouchers", return_value={}),
        ):
            with self.assertRaises(frappe.ValidationError):
                get_data(self.filters, "TZS")

    def test_conflicting_farmer_or_farm_is_detected(self):
        self.assertTrue(voucher_conflicts(frappe._dict(custom_farm="Farm-2"), "Farm-1", "Farmer-1"))
        self.assertTrue(voucher_conflicts(frappe._dict(custom_farmer="Farmer-2"), "Farm-1", "Farmer-1"))
        self.assertFalse(voucher_conflicts(frappe._dict(custom_farm="Farm-1"), "Farm-1", "Farmer-1"))

    def test_vouchers_are_scoped_to_accessible_submitted_documents(self):
        entries = [
            frappe._dict(voucher_type="Sales Invoice", voucher_no="SI-1"),
            frappe._dict(voucher_type="Purchase Invoice", voucher_no="PI-1"),
        ]
        meta = Mock()
        meta.is_submittable = 1
        meta.get_field.side_effect = lambda name: (
            frappe._dict(fieldtype="Link", options="Farm") if name == "custom_farm" else None
        )
        with (
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(frappe, "has_permission", side_effect=lambda doctype, ptype: doctype == "Sales Invoice"),
            patch.object(frappe, "get_meta", return_value=meta),
            patch.object(frappe, "get_list", return_value=[frappe._dict(name="SI-1", custom_farm="Farm-1")]) as get_list,
        ):
            vouchers = get_accessible_vouchers(entries)
        self.assertIn(("Sales Invoice", "SI-1"), vouchers)
        self.assertNotIn(("Purchase Invoice", "PI-1"), vouchers)
        self.assertEqual(get_list.call_args.kwargs["filters"]["docstatus"], 1)
        self.assertIn("custom_farm", get_list.call_args.kwargs["fields"])

    def test_farmer_direct_execution_is_rejected(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                execute(self.filters)
