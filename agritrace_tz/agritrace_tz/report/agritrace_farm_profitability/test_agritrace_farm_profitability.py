from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_farm_profitability.agritrace_farm_profitability import (
    execute,
    summarize,
)

MODULE = "agritrace_tz.agritrace_tz.report.agritrace_farm_profitability.agritrace_farm_profitability"


class TestFarmProfitability(UnitTestCase):
    def test_sums_mapped_cost_centers_without_assigning_unallocated_entries(self):
        entries = [
            {"allocation": "Mapped", "farmer": "F1", "farm": "Farm 1", "income": 100, "expense": 20},
            {"allocation": "Mapped", "farmer": "F1", "farm": "Farm 1", "income": -10, "expense": 5},
            {"allocation": "Unallocated - no mapping", "farmer": None, "farm": None, "income": 5, "expense": 40},
        ]
        rows = summarize(entries, "TZS")
        mapped = next(row for row in rows if row["farm"] == "Farm 1")
        unallocated = next(row for row in rows if row["farm"] is None)
        self.assertEqual((mapped["income"], mapped["expense"], mapped["surplus"]), (90, 25, 65))
        self.assertEqual((unallocated["income"], unallocated["expense"], unallocated["surplus"]), (5, 40, -35))
        self.assertEqual(mapped["currency"], "TZS")

    def test_execution_reuses_allocation_filters_and_labels_result_partial(self):
        filters = {"company": "C1", "farm": "Farm 1", "from_date": "2026-01-01", "to_date": "2026-12-31"}
        with (
            patch(f"{MODULE}.validate_filters", return_value="TZS"),
            patch(f"{MODULE}.get_data", return_value=[]) as get_data,
        ):
            _, rows, message = execute(filters)
        self.assertEqual(rows, [])
        self.assertEqual(get_data.call_args.args[0].farm, "Farm 1")
        self.assertIn("not necessarily total", message)
