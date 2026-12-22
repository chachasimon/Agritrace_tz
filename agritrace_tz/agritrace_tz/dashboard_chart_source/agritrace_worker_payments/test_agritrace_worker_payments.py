from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_worker_payments.agritrace_worker_payments import get

MODULE = "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_worker_payments.agritrace_worker_payments"


class TestWorkerPaymentsChart(UnitTestCase):
    def test_selects_one_currency_and_omits_unknown_amounts(self):
        filters = frappe._dict(currency="TZS")
        rows = [
            {"worker": "W1", "currency": "TZS", "owed": 100},
            {"worker": "W2", "currency": "USD", "owed": 5},
            {"worker": "W3", "currency": None, "owed": None},
        ]
        with (
            patch(f"{MODULE}.prepare_filters", return_value=filters),
            patch(f"{MODULE}.execute", return_value=([], rows, "")),
            patch.object(frappe.db, "exists", return_value=True),
        ):
            result = get()
        self.assertEqual(result["labels"], ["W1"])
        self.assertEqual(result["datasets"][0]["values"], [100])
        self.assertIn("unknown currencies excluded", result["datasets"][0]["name"])

    def test_multiple_currencies_require_an_explicit_selection(self):
        with (
            patch(f"{MODULE}.prepare_filters", return_value=frappe._dict()),
            patch(f"{MODULE}.execute", return_value=([], [
                {"worker": "W1", "currency": "TZS"},
                {"worker": "W2", "currency": "USD"},
            ], "")),
            self.assertRaises(frappe.ValidationError),
        ):
            get()
