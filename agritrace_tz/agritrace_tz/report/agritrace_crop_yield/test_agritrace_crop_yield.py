from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_crop_yield.agritrace_crop_yield import (
    execute,
    get_data,
)

MODULE = "agritrace_tz.agritrace_tz.report.agritrace_crop_yield.agritrace_crop_yield"


class TestCropYield(UnitTestCase):
    def test_sums_harvests_once_per_unit_and_leaves_missing_area_unknown(self):
        harvests = [
            ["H1", "F1", "Farm-1", "C1", "2026-01-01", "A", 10, "Kg", 15, "Maize", "S1"],
            ["H1", "F1", "Farm-1", "C1", "2026-01-01", "B", 5, "Kg", None, "Maize", "S1"],
            ["H2", "F1", "Farm-1", "C1", "2026-02-01", "A", 5, "Kg", 5, "Maize", "S1"],
            ["H3", "F1", "Farm-1", "C1", "2026-02-01", "A", 2, "Bag", 2, "Maize", "S1"],
            ["H4", "F1", "Farm-1", "C2", "2026-02-01", "A", 8, "Kg", 8, "Beans", "S1"],
            ["H5", "F1", "Farm-1", "C1", "2026-02-01", "A", 3, None, 3, "Maize", "S1"],
        ]
        cycles = [
            frappe._dict(name="C1", farmer="F1", farm="Farm-1", plot="P1", crop="Maize", cultivated_area=2.5, cultivated_area_unit="Acre"),
            frappe._dict(name="C2", farmer="F1", farm="Farm-1", plot="P1", crop="Beans", cultivated_area=None, cultivated_area_unit=None),
        ]
        with (
            patch(f"{MODULE}.get_harvest_rows", return_value=harvests),
            patch.object(frappe, "get_list", return_value=cycles),
        ):
            rows = get_data(frappe._dict())

        by_key = {(row["crop_cycle"], row["harvest_uom"]): row for row in rows}
        self.assertEqual(by_key[("C1", "Kg")]["harvested"], 20)
        self.assertEqual(by_key[("C1", "Kg")]["yield"], 8)
        self.assertEqual(by_key[("C1", "Kg")]["yield_unit"], "Kg / Acre")
        self.assertEqual(by_key[("C1", "Bag")]["yield"], 0.8)
        self.assertIsNone(by_key[("C2", "Kg")]["yield"])
        self.assertEqual(by_key[("C2", "Kg")]["yield_status"], "Missing or invalid area")
        self.assertIsNone(by_key[("C1", None)]["yield"])
        self.assertEqual(by_key[("C1", None)]["yield_status"], "Missing harvest UOM")

    def test_mismatched_cycle_ownership_is_rejected(self):
        harvests = [["H1", "F2", "Farm-2", "C1", "2026-01-01", "A", 1, "Kg"]]
        cycles = [frappe._dict(name="C1", farmer="F1", farm="Farm-1")]
        with (
            patch(f"{MODULE}.get_harvest_rows", return_value=harvests),
            patch.object(frappe, "get_list", return_value=cycles),
        ):
            with self.assertRaises(frappe.ValidationError):
                get_data(frappe._dict())

    def test_date_and_ownership_filters_are_forwarded_to_harvest_source(self):
        filters = frappe._dict(
            from_date="2026-02-01", to_date="2026-02-28", farmer="F1", farm="Farm-1"
        )
        harvests = [["H1", "F1", "Farm-1", "C1", "2026-02-10", "A", 12, "Kg"]]
        cycles = [
            frappe._dict(name="C1", farmer="F1", farm="Farm-1", plot="P1", crop="Maize", cultivated_area=3, cultivated_area_unit="Hectare")
        ]
        with (
            patch(f"{MODULE}.get_harvest_rows", return_value=harvests) as source,
            patch.object(frappe, "get_list", return_value=cycles),
        ):
            result = get_data(filters)
        source.assert_called_once_with(filters)
        self.assertEqual(result[0]["yield"], 4)
        self.assertEqual(result[0]["yield_unit"], "Kg / Hectare")

    def test_farmer_direct_access_and_grade_filter_are_rejected(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                execute()
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch.object(frappe, "has_permission", return_value=True),
        ):
            with self.assertRaises(frappe.ValidationError):
                execute({"produce_grade": "Grade A"})
