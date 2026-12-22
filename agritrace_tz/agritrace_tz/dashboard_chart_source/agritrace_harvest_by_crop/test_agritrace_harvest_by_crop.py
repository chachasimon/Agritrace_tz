from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop import (
    get,
)


class TestHarvestByCropChart(UnitTestCase):
    def test_chart_groups_harvest_quantities_by_crop_and_uom(self):
        rows = [
            [None, None, None, None, None, None, 10, "Kg", 15, "Maize", None],
            [None, None, None, None, None, None, 5, "Kg", None, "Maize", None],
            [None, None, None, None, None, None, 2, "Bag", 2, "Maize", None],
        ]
        with (
            patch(
                "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop.is_privileged_user",
                return_value=True,
            ),
            patch(
                "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop.get_data",
                return_value=rows,
            ) as get_data,
        ):
            result = get(from_date="2026-01-01", to_date="2026-12-31", refresh=1)

        self.assertEqual(result["labels"], ["Maize (Bag)", "Maize (Kg)"])
        self.assertEqual(result["datasets"][0]["values"], [2, 15])
        self.assertEqual(get_data.call_args.args[0].from_date, "2026-01-01")

    def test_chart_applies_selected_timespan(self):
        with (
            patch(
                "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop.is_privileged_user",
                return_value=True,
            ),
            patch(
                "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop.nowdate",
                return_value="2026-12-21",
            ),
            patch(
                "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop.get_data",
                return_value=[],
            ) as get_data,
        ):
            result = get(filters=[], timespan="Last Month")

        self.assertEqual(str(get_data.call_args.args[0].from_date)[:10], "2026-11-21")
        self.assertEqual(get_data.call_args.args[0].to_date, "2026-12-21")
        self.assertEqual(result["labels"], [])

    def test_chart_rejects_unrelated_users(self):
        with (
            patch(
                "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_harvest_by_crop.agritrace_harvest_by_crop.is_privileged_user",
                return_value=False,
            ),
            patch.object(frappe, "get_roles", return_value=[]),
            self.assertRaises(frappe.ValidationError),
        ):
            get()
