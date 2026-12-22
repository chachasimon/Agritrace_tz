from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_harvest_analysis.agritrace_harvest_analysis import (
    execute,
    get_data,
)


class TestHarvestAnalysis(UnitTestCase):
    def test_grouping_deduplicates_harvest_count_and_keeps_uoms_separate(self):
        rows = [
            ["H1", "F1", "Farm1", "C1", "2026-01-03", "Grade A", 10, "Kg", 15, "Maize", "S1"],
            ["H1", "F1", "Farm1", "C1", "2026-01-03", "Grade B", 5, "Kg", None, "Maize", "S1"],
            ["H2", "F1", "Farm1", "C1", "2026-01-04", "Grade A", 2, "Bag", 2, "Maize", "S1"],
        ]
        with patch(
            "agritrace_tz.agritrace_tz.report.agritrace_harvest_analysis.agritrace_harvest_analysis.get_harvest_rows",
            return_value=rows,
        ):
            result = get_data(frappe._dict(), "Month")
        by_uom = {row["uom"]: row for row in result}
        self.assertEqual(by_uom["Kg"]["quantity"], 15)
        self.assertEqual(by_uom["Kg"]["harvest_count"], 1)
        self.assertEqual(by_uom["Kg"]["group"], "2026-01")
        self.assertEqual(by_uom["Bag"]["quantity"], 2)

    def test_invalid_group_is_rejected(self):
        with self.assertRaises(frappe.ValidationError):
            execute({"group_by": "Invalid"})
