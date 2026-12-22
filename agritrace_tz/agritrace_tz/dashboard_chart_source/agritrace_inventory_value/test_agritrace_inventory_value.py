from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_inventory_value.agritrace_inventory_value import (
    get,
    inventory_rows,
)

MODULE = "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_inventory_value.agritrace_inventory_value"


class TestInventoryValue(UnitTestCase):
    def test_sums_values_by_farm_in_selected_company_currency(self):
        filters = frappe._dict(company="C1", to_date="2026-03-31", classification="Agricultural Input")
        rows = [
            {"farm": "F2", "balance_value": 20, "currency": "TZS"},
            {"farm": "F1", "balance_value": 10, "currency": "TZS"},
            {"farm": "F1", "balance_value": 5, "currency": "TZS"},
        ]
        with (
            patch(f"{MODULE}.prepare_filters", return_value=filters),
            patch(f"{MODULE}.execute", return_value=([], rows, "")) as report,
        ):
            result = get()
        report.assert_called_once_with(filters)
        self.assertEqual(result["labels"], ["F1", "F2"])
        self.assertEqual(result["datasets"][0]["values"], [15, 20])
        self.assertEqual(result["datasets"][0]["name"], "Stock Value - Agricultural Input (TZS, as of 2026-03-31)")

    def test_unknown_values_and_mixed_currencies_are_rejected(self):
        filters = frappe._dict(company="C1", to_date="2026-03-31")
        scenarios = [
            [{"farm": "F1", "balance_value": None, "currency": "TZS"}],
            [{"farm": "F1", "balance_value": 1, "currency": "TZS"},
             {"farm": "F2", "balance_value": 2, "currency": "USD"}],
        ]
        for rows in scenarios:
            with (
                self.subTest(rows=rows),
                patch(f"{MODULE}.prepare_filters", return_value=filters),
                patch(f"{MODULE}.execute", return_value=([], rows, "")),
                self.assertRaises(frappe.ValidationError),
            ):
                get()

    def test_fixed_classification_overrides_a_conflicting_filter(self):
        filters = frappe._dict(company="C1", to_date="2026-03-31", classification="Harvested Produce")
        with (
            patch(f"{MODULE}.prepare_filters", return_value=filters),
            patch(f"{MODULE}.execute", return_value=([], [], "")) as report,
        ):
            inventory_rows(filters, None, None, None, classification="Agricultural Input")
        self.assertEqual(report.call_args.args[0].classification, "Agricultural Input")
