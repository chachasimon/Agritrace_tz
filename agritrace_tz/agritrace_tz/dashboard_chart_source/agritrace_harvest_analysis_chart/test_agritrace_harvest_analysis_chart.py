from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_analysis_chart.agritrace_harvest_analysis_chart import (
    get,
)

MODULE = (
    "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_analysis_chart."
    "agritrace_harvest_analysis_chart"
)


class TestHarvestAnalysisChart(UnitTestCase):
    def test_trends_and_grades_keep_units_separate(self):
        rows = [
            ["H1", None, None, None, "2026-01-02", "A", 10, "Kg", 15, "Maize", None],
            ["H1", None, None, None, "2026-01-02", "B", 5, "Kg", None, "Maize", None],
            ["H2", None, None, None, "2026-02-02", "A", 2, "Bag", 2, "Maize", None],
        ]
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch(f"{MODULE}.get_data", return_value=rows) as get_data,
        ):
            trends = get(
                chart_name="AgriTrace Harvest Production Trends",
                from_date="2026-01-01",
                to_date="2026-02-28",
            )
            grades = get(chart_name="AgriTrace Harvest Grade Distribution")

        self.assertEqual(trends["labels"], ["2026-01", "2026-02"])
        self.assertEqual(trends["datasets"], [
            {"name": "Bag", "values": [0, 2]},
            {"name": "Kg", "values": [15, 0]},
        ])
        self.assertEqual(grades["labels"], ["A", "B"])
        self.assertEqual(grades["datasets"], [
            {"name": "Bag", "values": [2, 0]},
            {"name": "Kg", "values": [10, 5]},
        ])
        self.assertEqual(get_data.call_args_list[0].args[0].from_date, "2026-01-01")

    def test_unrelated_user_cannot_call_chart_directly(self):
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=False),
            patch(f"{MODULE}.get_data") as get_data,
        ):
            with self.assertRaises(frappe.ValidationError):
                get(chart_name="AgriTrace Harvest Production Trends")
        get_data.assert_not_called()

    def test_unknown_chart_name_is_rejected(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=True):
            with self.assertRaises(frappe.ValidationError):
                get(chart_name="Invalid")
