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
            side_effect=lambda doctype, filters=None: 2 if doctype == "Crop Cycle" else 3 if doctype == "Agricultural Activity" else 4,
        ), patch(
            "agritrace_tz.agritrace_tz.api.frappe.db.sql",
            side_effect=lambda *args, **kwargs: [(1200.0,), (3200.0,)],
        ), patch(
            "agritrace_tz.agritrace_tz.api.frappe.db.get_value",
            return_value="Farmer One",
        ):
            payload = get_farmer_dashboard_summary()

        self.assertEqual(payload["farmer"], "FARM-001")
        self.assertEqual(payload["metrics"]["farm_count"], 1)
        self.assertEqual(payload["metrics"]["expense_total"], 1200.0)
        self.assertEqual(payload["metrics"]["income_total"], 3200.0)
