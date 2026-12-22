from importlib import import_module
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.reporting_permissions import restrict_manager_farm


class TestReportingPermissions(UnitTestCase):
    def test_manager_without_explicit_farm_is_denied(self):
        with patch.dict(frappe.session, {"user": "manager"}), patch.object(
            frappe, "get_roles", return_value=["AgriTrace Manager"]
        ), patch.object(frappe, "get_all", return_value=[]), self.assertRaises(frappe.PermissionError):
            restrict_manager_farm({})

    def test_manager_is_limited_to_explicit_farms(self):
        with patch.dict(frappe.session, {"user": "manager"}), patch.object(
            frappe, "get_roles", return_value=["AgriTrace Manager"]
        ), patch.object(frappe, "get_all", return_value=["Farm A"]):
            filters = {}
            restrict_manager_farm(filters)
            self.assertEqual(filters["farm"], "Farm A")
            with self.assertRaises(frappe.PermissionError):
                restrict_manager_farm({"farm": "Farm B"})

    def test_manager_with_multiple_farms_must_select_one(self):
        with patch.dict(frappe.session, {"user": "manager"}), patch.object(
            frappe, "get_roles", return_value=["AgriTrace Manager"]
        ), patch.object(frappe, "get_all", return_value=["Farm A", "Farm B"]):
            with self.assertRaises(frappe.PermissionError):
                restrict_manager_farm({})
            filters = {"farm": "Farm B"}
            restrict_manager_farm(filters)
            self.assertEqual(filters["farm"], "Farm B")

    def test_direct_report_paths_reject_other_farms(self):
        paths = (
            ("agritrace_crop_production_report.agritrace_crop_production_report", "get_data"),
            ("agritrace_farm_performance_report.agritrace_farm_performance_report", "get_data"),
            ("agritrace_farm_financial_performance_report.agritrace_farm_financial_performance_report", "get_data"),
            ("agritrace_farm_ledger_allocation.agritrace_farm_ledger_allocation", "validate_filters"),
            ("agritrace_farm_inventory_valuation.agritrace_farm_inventory_valuation", "get_owned_warehouses"),
            ("agritrace_procurement_expenditure.agritrace_procurement_expenditure", "execute"),
            ("agritrace_invoice_ledger_summary.agritrace_invoice_ledger_summary", "execute"),
            ("agritrace_worker_assignments.agritrace_worker_assignments", "execute"),
            ("agritrace_worker_attendance.agritrace_worker_attendance", "execute"),
            ("farm_worker_payment_register.farm_worker_payment_register", "execute"),
            ("agritrace_worker_costs_by_activity.agritrace_worker_costs_by_activity", "execute"),
            ("agritrace_worker_costs_by_farm.agritrace_worker_costs_by_farm", "execute"),
        )
        with patch.dict(frappe.session, {"user": "manager"}), patch.object(
            frappe, "get_roles", return_value=["AgriTrace Manager"]
        ), patch.object(frappe, "get_all", return_value=["Farm A"]):
            for path, method in paths:
                with self.subTest(path=path), self.assertRaises(frappe.PermissionError):
                    module = import_module(f"agritrace_tz.agritrace_tz.report.{path}")
                    getattr(module, method)(frappe._dict(farm="Farm B"))
