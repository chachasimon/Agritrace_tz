from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_ledger_trends.agritrace_ledger_trends import (
    get,
)

MODULE = "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_ledger_trends.agritrace_ledger_trends"


class TestLedgerTrends(UnitTestCase):
    def test_chart_groups_income_and_expenses_by_month(self):
        filters = frappe._dict(company="Company-1", from_date="2026-01-01", to_date="2026-02-28")
        rows = [
            {"month": "2026-02", "income": 10, "expense": 3},
            {"month": "2026-01", "income": 100, "expense": 20},
            {"month": "2026-01", "income": -5, "expense": 4},
        ]
        with (
            patch(f"{MODULE}.prepare_filters", return_value=filters),
            patch(f"{MODULE}.validate_filters", return_value="TZS"),
            patch(f"{MODULE}.get_data", return_value=rows) as get_data,
        ):
            result = get()
        get_data.assert_called_once_with(filters, "TZS", group_by_month=True)
        self.assertEqual(result["labels"], ["2026-01", "2026-02"])
        self.assertEqual(result["datasets"], [
            {"name": "Ledger Income (TZS)", "values": [95, 10]},
            {"name": "Ledger Expense (TZS)", "values": [24, 3]},
        ])

    def test_chart_rejects_farmer_before_reading_ledger(self):
        with (
            patch(f"{MODULE}.prepare_filters", return_value=frappe._dict(
                company="Company-1", from_date="2026-01-01", to_date="2026-02-28"
            )),
            patch(
                "agritrace_tz.agritrace_tz.report.agritrace_farm_ledger_allocation.agritrace_farm_ledger_allocation.is_privileged_user",
                return_value=False,
            ),
            patch(f"{MODULE}.get_data") as get_data,
        ):
            with self.assertRaises(frappe.ValidationError):
                get()
        get_data.assert_not_called()

    def test_farm_filter_labels_figures_as_mapped(self):
        filters = frappe._dict(company="Company-1", farm="Farm-1", from_date="2026-01-01", to_date="2026-02-28")
        with (
            patch(f"{MODULE}.prepare_filters", return_value=filters),
            patch(f"{MODULE}.validate_filters", return_value="TZS"),
            patch(f"{MODULE}.get_data", return_value=[]),
        ):
            result = get()
        self.assertEqual(result["datasets"][0]["name"], "Mapped Ledger Income (TZS)")
        self.assertEqual(result["datasets"][1]["name"], "Mapped Ledger Expense (TZS)")
