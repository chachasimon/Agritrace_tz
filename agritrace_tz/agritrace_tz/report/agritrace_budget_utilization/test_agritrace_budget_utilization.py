from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_budget_utilization.agritrace_budget_utilization import (
    allocate,
    execute,
    get_data,
)

MODULE = "agritrace_tz.agritrace_tz.report.agritrace_budget_utilization.agritrace_budget_utilization"


class TestBudgetUtilization(UnitTestCase):
    def setUp(self):
        self.filters = frappe._dict(company="C1", from_date="2026-01-01", to_date="2026-12-31")
        self.budget = frappe._dict(
            name="B1", farmer="F1", farm="Farm-1", crop_cycle=None,
            budget_start_date="2026-01-01", budget_end_date="2026-12-31",
        )
        self.line = frappe._dict(parent="B1", budget_type="Expense", budget_category="Seeds", planned_amount=500)
        self.mapping = frappe._dict(
            farm_budget="B1", company="C1", farmer="F1", farm="Farm-1",
            budget_type="Expense", budget_category="Seeds", account="A1",
        )
        self.account = frappe._dict(name="A1", company="C1", root_type="Expense", is_group=0)
        self.center = frappe._dict(
            farm="Farm-1", crop_cycle=None, valid_from="2026-01-01", valid_to="2026-12-31"
        )
        self.entry = {
            "allocation": "Mapped", "account": "A1", "posting_date": "2026-02-01",
            "farmer": "F1", "farm": "Farm-1", "crop_cycle": None, "income": 0, "expense": 100,
        }

    def test_mapped_actuals_are_counted_once_and_unmapped_lines_remain_unknown(self):
        other_line = frappe._dict(parent="B1", budget_type="Expense", budget_category="Labour", planned_amount=400)
        rows = allocate(
            [self.budget], [self.line, other_line], [self.mapping], [self.account], [self.center],
            [self.entry], self.filters, "TZS",
        )
        by_category = {row["category"]: row for row in rows}
        self.assertEqual(by_category["Seeds"]["actual"], 100)
        self.assertEqual(by_category["Seeds"]["percentage"], 20)
        self.assertEqual(by_category["Seeds"]["attribution_status"], "Mapped accounts only")
        self.assertIsNone(by_category["Labour"]["actual"])
        self.assertIsNone(by_category["Labour"]["percentage"])

    def test_overlap_with_unselected_budget_is_unknown_not_double_counted(self):
        other = frappe._dict(
            name="B2", farmer="F1", farm="Farm-1", crop_cycle=None,
            budget_start_date="2026-02-01", budget_end_date="2026-02-28",
        )
        line = frappe._dict(parent="B2", budget_type="Expense", budget_category="Seeds", planned_amount=100)
        mapping = frappe._dict(**{**self.mapping, "farm_budget": "B2"})
        rows = allocate(
            [self.budget, other], [self.line, line], [self.mapping, mapping],
            [self.account], [self.center], [self.entry], self.filters, "TZS", {"B1"},
        )
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["actual"])
        self.assertEqual(rows[0]["attribution_status"], "Attribution unknown")

    def test_unallocated_or_missing_cycle_attribution_remains_unknown(self):
        self.budget.crop_cycle = "Cycle-1"
        self.center.crop_cycle = "Cycle-1"
        for entry in (
            {**self.entry, "allocation": "Unallocated - no mapping", "farm": None, "farmer": None},
            self.entry,
        ):
            with self.subTest(entry=entry):
                row = allocate(
                    [self.budget], [self.line], [self.mapping], [self.account], [self.center],
                    [entry], self.filters, "TZS",
                )[0]
                self.assertIsNone(row["actual"])
                self.assertEqual(row["attribution_status"], "Attribution unknown")

    def test_dedicated_cycle_excludes_other_cycles_and_keeps_mapped_cycle(self):
        self.budget.crop_cycle = "Cycle-1"
        self.center.crop_cycle = "Cycle-1"
        entries = [
            {**self.entry, "crop_cycle": "Cycle-1"},
            {**self.entry, "crop_cycle": "Cycle-2", "expense": 300},
        ]
        row = allocate(
            [self.budget], [self.line], [self.mapping], [self.account], [self.center],
            entries, self.filters, "TZS",
        )[0]
        self.assertEqual(row["actual"], 100)

    def test_missing_or_incomplete_cost_center_coverage_is_unknown(self):
        for centers in ([], [frappe._dict(
            farm="Farm-1", crop_cycle=None, valid_from="2026-01-01", valid_to="2026-06-30"
        )]):
            with self.subTest(centers=centers):
                row = allocate(
                    [self.budget], [self.line], [self.mapping], [self.account], centers,
                    [], self.filters, "TZS",
                )[0]
                self.assertIsNone(row["actual"])
                self.assertIsNone(row["percentage"])

    def test_adjacent_cost_center_mappings_cover_the_budget_period(self):
        centers = [
            frappe._dict(farm="Farm-1", crop_cycle=None, valid_from="2026-01-01", valid_to="2026-06-30"),
            frappe._dict(farm="Farm-1", crop_cycle=None, valid_from="2026-07-01", valid_to=None),
        ]
        row = allocate(
            [self.budget], [self.line], [self.mapping], [self.account], centers,
            [self.entry], self.filters, "TZS",
        )[0]
        self.assertEqual(row["actual"], 100)

    def test_date_selection_checks_overlapping_competing_budgets(self):
        self.filters.from_date = "2026-01-01"
        self.filters.to_date = "2026-01-31"
        competitor = frappe._dict(
            name="B2", farmer="F1", farm="Farm-1", crop_cycle=None,
            budget_start_date="2026-02-01", budget_end_date="2026-02-28",
        )
        with (
            patch.object(frappe, "get_list", side_effect=[
                [self.budget, competitor],
                [frappe._dict(name="Farm-1", farmer="F1")],
                [self.mapping, frappe._dict(**{**self.mapping, "farm_budget": "B2"})],
                [self.account],
                [self.center],
            ]),
            patch.object(frappe.db, "sql", return_value=[
                self.line,
                frappe._dict(parent="B2", budget_type="Expense", budget_category="Seeds", planned_amount=100),
            ]),
            patch(f"{MODULE}.get_ledger_data", return_value=[self.entry]) as ledger,
        ):
            rows = get_data(self.filters, "TZS")
        self.assertEqual([row["budget"] for row in rows], ["B1"])
        self.assertIsNone(rows[0]["actual"])
        self.assertEqual(str(ledger.call_args.args[0].to_date), "2026-12-31")

    def test_farmer_direct_access_is_rejected(self):
        with (
            patch(
                "agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation.agritrace_farm_ledger_allocation.is_privileged_user",
                return_value=False,
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            execute(self.filters)
