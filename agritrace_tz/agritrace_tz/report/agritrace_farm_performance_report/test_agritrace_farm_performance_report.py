from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_farm_performance_report.agritrace_farm_performance_report import (
    get_data,
)


class TestFarmPerformanceReport(UnitTestCase):
    def test_season_cycle_and_planting_dates_are_applied(self):
        filters = frappe._dict(
            farmer="Farmer-1",
            crop_cycle="Cycle-1",
            agricultural_season="Season-1",
            from_date="2026-01-01",
            to_date="2026-12-31",
        )
        with patch.object(frappe, "get_list", return_value=[]) as get_list:
            self.assertEqual(get_data(filters), [])

        conditions = get_list.call_args.kwargs["filters"]
        self.assertEqual(conditions["farmer"], "Farmer-1")
        self.assertEqual(conditions["name"], "Cycle-1")
        self.assertEqual(conditions["agricultural_season"], "Season-1")
        self.assertEqual(
            conditions["planting_date"],
            ["between", ["2026-01-01", "2026-12-31"]],
        )

    def test_invalid_date_range_is_rejected(self):
        with self.assertRaises(frappe.ValidationError):
            get_data(frappe._dict(from_date="2026-12-31", to_date="2026-01-01"))
