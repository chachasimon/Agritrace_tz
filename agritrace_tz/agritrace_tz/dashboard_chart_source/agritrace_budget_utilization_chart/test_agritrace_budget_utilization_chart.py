from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_budget_utilization_chart.agritrace_budget_utilization_chart import get

MODULE = "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_budget_utilization_chart.agritrace_budget_utilization_chart"


class TestBudgetUtilizationChart(UnitTestCase):
    def test_unknown_percentages_are_omitted_not_shown_as_zero(self):
        filters = frappe._dict(company="C1", from_date="2026-01-01", to_date="2026-12-31")
        rows = [
            {"budget": "B1", "budget_type": "Expense", "category": "Seeds", "percentage": 20},
            {"budget": "B1", "budget_type": "Expense", "category": "Labour", "percentage": None},
            {"budget": "B2", "budget_type": "Expense", "category": "Seeds", "percentage": 0},
        ]
        with (
            patch(f"{MODULE}.prepare_filters", return_value=filters),
            patch(f"{MODULE}.execute", return_value=([], rows, "")) as report,
        ):
            result = get()
        report.assert_called_once_with(filters)
        self.assertEqual(result["labels"], ["B1 - Expense - Seeds", "B2 - Expense - Seeds"])
        self.assertEqual(result["datasets"][0]["values"], [20, 0])
        self.assertIn("unknowns omitted", result["datasets"][0]["name"])
