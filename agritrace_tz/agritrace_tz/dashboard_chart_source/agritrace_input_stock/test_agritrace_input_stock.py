from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_input_stock.agritrace_input_stock import get

MODULE = "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_input_stock.agritrace_input_stock"


class TestInputStock(UnitTestCase):
    def test_chart_keeps_item_units_separate_and_requests_only_inputs(self):
        filters = frappe._dict(to_date="2026-03-31")
        rows = [
            {"item_code": "Seed", "stock_uom": "Kg", "balance_qty": 3},
            {"item_code": "Seed", "stock_uom": "Kg", "balance_qty": 2},
            {"item_code": "Seed", "stock_uom": "Bag", "balance_qty": 1},
        ]
        with patch(f"{MODULE}.inventory_rows", return_value=(filters, rows)) as get_rows:
            result = get()
        self.assertEqual(get_rows.call_args.kwargs["classification"], "Agricultural Input")
        self.assertEqual(result["labels"], ["Seed (Bag)", "Seed (Kg)"])
        self.assertEqual(result["datasets"][0]["values"], [1, 5])

    def test_chart_does_not_invent_missing_stock_quantity(self):
        with (
            patch(f"{MODULE}.inventory_rows", return_value=(
                frappe._dict(to_date="2026-03-31"),
                [{"item_code": "Seed", "stock_uom": "Kg", "balance_qty": None}],
            )),
            self.assertRaises(frappe.ValidationError),
        ):
            get()
