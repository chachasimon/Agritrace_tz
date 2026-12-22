from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_crop_production_report.agritrace_crop_production_report import (
    get_data,
)


class TestCropProductionReport(UnitTestCase):
    def test_submitted_harvests_use_authorized_cycles_and_count_totals_once(self):
        filters = frappe._dict(
            farmer="Farmer-1",
            farm="Farm-1",
            crop="Maize",
            agricultural_season="Season-1",
            from_date="2026-01-01",
            to_date="2026-12-31",
        )
        cycle = frappe._dict(name="Cycle-1", crop="Maize", agricultural_season="Season-1")
        harvest = frappe._dict(
            name="Harvest-001",
            farmer="Farmer-1",
            farm="Farm-1",
            crop_cycle="Cycle-1",
            harvest_date="2026-05-01",
            total_quantity=15,
            uom="Kg",
        )
        details = [
            frappe._dict(parent="Harvest-001", produce_grade="Grade A", quantity=10, uom="Kg"),
            frappe._dict(parent="Harvest-001", produce_grade="Grade B", quantity=5, uom="Kg"),
        ]
        with (
            patch.object(frappe, "get_list", side_effect=[[cycle], [harvest]]) as get_list,
            patch.object(frappe.db, "sql", return_value=details) as sql,
        ):
            rows = get_data(filters)

        cycle_filters = get_list.call_args_list[0].kwargs["filters"]
        harvest_filters = get_list.call_args_list[1].kwargs["filters"]
        self.assertEqual(cycle_filters["crop"], "Maize")
        self.assertEqual(cycle_filters["agricultural_season"], "Season-1")
        self.assertIn(["docstatus", "=", 1], harvest_filters)
        self.assertIn(["crop_cycle", "in", ["Cycle-1"]], harvest_filters)
        self.assertIn(["harvest_date", ">=", "2026-01-01"], harvest_filters)
        self.assertIn(["harvest_date", "<=", "2026-12-31"], harvest_filters)
        self.assertEqual(sql.call_args.args[1]["record_names"], ("Harvest-001",))
        self.assertEqual([row[6] for row in rows], [10, 5])
        self.assertEqual([row[8] for row in rows], [15, None])
        self.assertEqual(rows[0][9:], ["Maize", "Season-1"])

    def test_no_accessible_cycles_returns_no_data(self):
        with (
            patch.object(frappe, "get_list", return_value=[]),
            patch.object(frappe.db, "sql") as sql,
        ):
            self.assertEqual(get_data(frappe._dict(farmer="Other Farmer")), [])
        sql.assert_not_called()

    def test_invalid_date_range_is_rejected(self):
        with self.assertRaises(frappe.ValidationError):
            get_data(frappe._dict(from_date="2026-12-31", to_date="2026-01-01"))
