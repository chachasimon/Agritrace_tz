from datetime import date
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from agritrace_tz.agritrace_tz.api import get_farmer_dashboard_summary
from agritrace_tz.agritrace_tz.farmer_portal import ensure_farmer_portal_access


class TestFarmerPortalSecurity(FrappeTestCase):
    def test_guest_portal_access_redirects(self):
        with patch(
            "agritrace_tz.agritrace_tz.farmer_portal.frappe.redirect",
            side_effect=RuntimeError("redirect"),
        ):
            with self.assertRaises(RuntimeError):
                ensure_farmer_portal_access("/farmer-dashboard", user="Guest")

    def test_linked_farmer_user_is_allowed(self):
        with patch(
            "agritrace_tz.agritrace_tz.farmer_portal.frappe.get_roles",
            return_value=["Farmer"],
        ), patch(
            "agritrace_tz.agritrace_tz.farmer_portal.get_linked_farmer",
            return_value="FARM-001",
        ):
            self.assertEqual(
                ensure_farmer_portal_access("/farmer-dashboard", user="farmer@example.com"),
                "FARM-001",
            )

    def test_unlinked_farmer_user_is_rejected(self):
        with patch(
            "agritrace_tz.agritrace_tz.farmer_portal.frappe.get_roles",
            return_value=["Farmer"],
        ), patch(
            "agritrace_tz.agritrace_tz.farmer_portal.get_linked_farmer",
            return_value=None,
        ):
            with self.assertRaises(frappe.PermissionError):
                ensure_farmer_portal_access("/farmer-dashboard", user="farmer@example.com")

    def test_dashboard_summary_resolves_logged_in_farmer_without_fallback(self):
        def count_records(doctype, filters=None):
            if doctype == "Farm":
                self.assertEqual(filters, {"farmer": "FARM-001", "status": "Active"})
                return 7
            if doctype == "Crop Cycle":
                return 2
            if doctype == "Agricultural Activity":
                return 3
            return 4

        def sum_records(query, parameters):
            if "tabFarm Expense" in query:
                return [(1200.0,)]
            if "tabFarm Income" in query:
                return [(3200.0,)]
            self.fail(f"Unexpected dashboard total query: {query}")

        with patch("agritrace_tz.agritrace_tz.api.frappe.session.user", "farmer@example.com"), patch(
            "agritrace_tz.agritrace_tz.api.frappe.get_roles",
            return_value=["Farmer"],
        ), patch(
            "agritrace_tz.agritrace_tz.api.get_linked_farmer",
            return_value="FARM-001",
        ), patch(
            "agritrace_tz.agritrace_tz.api.frappe.get_all",
            return_value=[{"name": "F-01", "farm_name": "Alpha", "status": "Active"}],
        ), patch(
            "agritrace_tz.agritrace_tz.api.frappe.db.count",
            side_effect=count_records,
        ), patch(
            "agritrace_tz.agritrace_tz.api.frappe.db.sql",
            side_effect=sum_records,
        ) as sql_mock, patch(
            "agritrace_tz.agritrace_tz.api.nowdate",
            return_value="2026-12-31",
        ), patch(
            "agritrace_tz.agritrace_tz.api.frappe.db.get_value",
            return_value="Farmer One",
        ):
            payload = get_farmer_dashboard_summary()

        self.assertEqual(payload["farmer"], "FARM-001")
        self.assertEqual(payload["metrics"]["farm_count"], 7)
        self.assertEqual(payload["metrics"]["expense_total"], 1200.0)
        self.assertEqual(payload["metrics"]["income_total"], 3200.0)
        self.assertEqual(len(payload["farms"]), 1)

        expense_query, expense_parameters = sql_mock.call_args_list[0].args
        income_query, income_parameters = sql_mock.call_args_list[1].args
        self.assertIn("expense_date BETWEEN %s AND %s", expense_query)
        self.assertIn("income_date BETWEEN %s AND %s", income_query)
        expected_period = ("FARM-001", date(2026, 1, 1), date(2026, 12, 31))
        self.assertEqual(expense_parameters, expected_period)
        self.assertEqual(income_parameters, expected_period)
