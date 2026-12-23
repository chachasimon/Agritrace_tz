from datetime import date
from importlib import import_module
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.website.page_renderers.template_page import TemplatePage

from agritrace_tz.agritrace_tz.api import get_farmer_dashboard_summary
from agritrace_tz.agritrace_tz.farmer_portal import ensure_farmer_portal_access

my_farms_page = import_module("agritrace_tz.www.my_farms")
crop_planning_page = import_module("agritrace_tz.www.crop_planning")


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

    def test_my_farms_lists_all_accessible_farms_for_linked_farmer(self):
        portal_context = {
            "current_user": "farmer@example.com",
            "current_farmer": "FARM-001",
            "farmer_name": "Farmer One",
            "page_title": "My Farms",
        }
        farms = [frappe._dict(farm_name=f"Farm {i}") for i in range(25)]
        context = frappe._dict()
        with patch.object(my_farms_page, "get_farmer_portal_context", return_value=portal_context), patch.object(
            my_farms_page.frappe, "get_list", return_value=farms
        ) as get_list:
            my_farms_page.get_context(context)

        self.assertEqual(context.farms, farms)
        self.assertEqual(context.no_cache, 1)
        self.assertEqual(get_list.call_args.args, ("Farm",))
        self.assertEqual(get_list.call_args.kwargs["filters"], {"farmer": "FARM-001"})
        self.assertEqual(get_list.call_args.kwargs["limit_page_length"], 0)

    def test_my_farms_controller_is_discoverable(self):
        page = TemplatePage("my-farms")
        page.set_pymodule()
        self.assertEqual(page.pymodule_name, "agritrace_tz.www.my_farms")

    def test_my_farms_does_not_query_without_portal_access(self):
        with patch.object(
            my_farms_page, "get_farmer_portal_context", side_effect=frappe.PermissionError
        ), patch.object(my_farms_page.frappe, "get_list") as get_list:
            with self.assertRaises(frappe.PermissionError):
                my_farms_page.get_context(frappe._dict())

        get_list.assert_not_called()

    def test_crop_planning_lists_all_accessible_cycles_for_linked_farmer(self):
        portal_context = {
            "current_user": "farmer@example.com",
            "current_farmer": "FARM-001",
            "farmer_name": "Farmer One",
            "page_title": "Crop Planning",
        }
        cycles = [frappe._dict(farm="Farm B" if i % 2 else "Farm A") for i in range(25)]
        context = frappe._dict()
        with patch.object(
            crop_planning_page, "get_farmer_portal_context", return_value=portal_context
        ) as access, patch.object(crop_planning_page.frappe, "get_list", return_value=cycles) as get_list:
            crop_planning_page.get_context(context)

        access.assert_called_once_with("/crop-planning", "Crop Planning")
        self.assertEqual(context.crop_cycles, cycles)
        self.assertEqual(context.cycle_farms, ["Farm A", "Farm B"])
        self.assertEqual(context.no_cache, 1)
        self.assertEqual(get_list.call_args.args, ("Crop Cycle",))
        self.assertEqual(get_list.call_args.kwargs["filters"], {"farmer": "FARM-001"})
        self.assertEqual(get_list.call_args.kwargs["limit_page_length"], 0)

    def test_crop_planning_controller_is_discoverable(self):
        page = TemplatePage("crop-planning")
        page.set_pymodule()
        self.assertEqual(page.pymodule_name, "agritrace_tz.www.crop_planning")

    def test_crop_planning_does_not_query_without_portal_access(self):
        with patch.object(
            crop_planning_page, "get_farmer_portal_context", side_effect=frappe.PermissionError
        ), patch.object(crop_planning_page.frappe, "get_list") as get_list:
            with self.assertRaises(frappe.PermissionError):
                crop_planning_page.get_context(frappe._dict())

        get_list.assert_not_called()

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
