from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_input_issuance_trends.agritrace_input_issuance_trends import get

MODULE = "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_input_issuance_trends.agritrace_input_issuance_trends"


class TestInputIssuanceTrends(UnitTestCase):
    def test_groups_by_month_item_and_unit_without_merging_units(self):
        filters = frappe._dict(company="C1", from_date="2026-01-01", to_date="2026-02-28")
        rows = [
            {"posting_datetime": "2026-01-01 10:00:00", "item_code": "Seed", "stock_uom": "Kg", "quantity": 3},
            {"posting_datetime": "2026-01-02 10:00:00", "item_code": "Seed", "stock_uom": "Kg", "quantity": 2},
            {"posting_datetime": "2026-02-01 10:00:00", "item_code": "Seed", "stock_uom": "Bag", "quantity": 1},
        ]
        with (
            patch(f"{MODULE}.prepare_filters", return_value=filters),
            patch(f"{MODULE}.execute", return_value=([], rows, "")),
        ):
            result = get()
        self.assertEqual(result["labels"], ["2026-01", "2026-02"])
        self.assertEqual(result["datasets"][0]["values"], [0, 1])
        self.assertEqual(result["datasets"][1]["values"], [5, 0])
