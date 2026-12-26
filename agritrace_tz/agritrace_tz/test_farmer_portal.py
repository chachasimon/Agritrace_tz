from datetime import date
from decimal import Decimal
from importlib import import_module
from unittest.mock import Mock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.website.page_renderers.template_page import TemplatePage

from agritrace_tz.agritrace_tz.api import get_farmer_dashboard_summary
from agritrace_tz.agritrace_tz.farmer_portal import ensure_farmer_portal_access

my_farms_page = import_module("agritrace_tz.www.my_farms")
crop_planning_page = import_module("agritrace_tz.www.crop_planning")
operations_page = import_module("agritrace_tz.www.operations")
financials_page = import_module("agritrace_tz.www.financials")
inventory_page = import_module("agritrace_tz.www.inventory")
reports_page = import_module("agritrace_tz.www.reports")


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

    def test_operations_lists_only_the_linked_farmers_records(self):
        portal_context = {
            "current_user": "farmer@example.com",
            "current_farmer": "FARM-001",
            "farmer_name": "Farmer One",
            "page_title": "Operations",
        }
        activities = [frappe._dict(farm="Farm A")]
        assignments = [frappe._dict(farm="Farm B")]
        context = frappe._dict()
        with patch.object(
            operations_page, "get_farmer_portal_context", return_value=portal_context
        ) as access, patch.object(
            frappe, "get_list", side_effect=[activities, assignments]
        ) as get_list, patch.object(frappe, "get_roles", return_value=[]):
            operations_page.get_context(context)

        access.assert_called_once_with("/operations", "Operations")
        self.assertEqual(context.activities, activities)
        self.assertEqual(context.assignments, assignments)
        self.assertEqual(context.reviewable_work, {})
        self.assertEqual(context.no_cache, 1)
        for call in get_list.call_args_list:
            self.assertEqual(call.kwargs["filters"], {"farmer": "FARM-001"})
            self.assertEqual(call.kwargs["limit_page_length"], 0)

    def test_operations_does_not_query_without_portal_access(self):
        with patch.object(
            operations_page, "get_farmer_portal_context", side_effect=frappe.PermissionError
        ), patch.object(frappe, "get_list") as get_list:
            with self.assertRaises(frappe.PermissionError):
                operations_page.get_context(frappe._dict())
        get_list.assert_not_called()

    def test_financials_lists_all_accessible_records_without_currency_totals(self):
        portal_context = {
            "current_user": "farmer@example.com",
            "current_farmer": "FARM-001",
            "farmer_name": "Farmer One",
            "page_title": "Financials",
        }
        incomes = [
            frappe._dict(
                name=f"I-{i}", farm="Farm A", crop_cycle=None, income_date=date(2026, 1, 1),
                income_category="Crop Sales", amount=10, payment_method=None,
            ) for i in range(25)
        ]
        expenses = [
            frappe._dict(
                name="E-1", farm="Farm B", crop_cycle="Cycle B", expense_date=date(2026, 2, 1),
                expense_category="Seeds", amount=0, payment_method="Cash",
            )
        ]
        context = frappe._dict()
        with patch.object(
            financials_page, "get_farmer_portal_context", return_value=portal_context
        ) as access, patch.object(frappe, "get_list", side_effect=[incomes, expenses]) as get_list:
            financials_page.get_context(context)

        access.assert_called_once_with("/financials", "Financials")
        self.assertEqual((context.income_count, context.expense_count), (25, 1))
        self.assertEqual(context.records[0]["name"], "E-1")
        self.assertEqual(context.records[0]["amount"], 0)
        self.assertEqual(context.record_farms, ["Farm A", "Farm B"])
        self.assertEqual(context.no_cache, 1)
        self.assertEqual([call.args[0] for call in get_list.call_args_list], ["Farm Income", "Farm Expense"])
        for call in get_list.call_args_list:
            self.assertEqual(call.kwargs["filters"], {"farmer": "FARM-001"})
            self.assertEqual(call.kwargs["limit_page_length"], 0)

    def test_financials_does_not_query_without_portal_access(self):
        with patch.object(
            financials_page, "get_farmer_portal_context", side_effect=frappe.PermissionError
        ), patch.object(frappe, "get_list") as get_list:
            with self.assertRaises(frappe.PermissionError):
                financials_page.get_context(frappe._dict())
        get_list.assert_not_called()

    def test_financials_does_not_hide_expense_permission_errors(self):
        portal_context = {
            "current_user": "farmer@example.com", "current_farmer": "FARM-001",
            "farmer_name": "Farmer One", "page_title": "Financials",
        }
        with patch.object(
            financials_page, "get_farmer_portal_context", return_value=portal_context
        ), patch.object(frappe, "get_list", side_effect=[[], frappe.PermissionError]):
            with self.assertRaises(frappe.PermissionError):
                financials_page.get_context(frappe._dict())

    def test_inventory_shows_only_accessible_stock_in_owned_warehouses(self):
        portal_context = {
            "current_user": "farmer@example.com", "current_farmer": "FARM-001",
            "farmer_name": "Farmer One", "page_title": "Inventory",
        }
        warehouses = {
            "WH-1": frappe._dict(name="WH-1", custom_farm="Farm A", custom_farmer="FARM-001"),
            "WH-2": frappe._dict(name="WH-2", custom_farm="Farm B", custom_farmer="OTHER"),
        }
        bins = [
            frappe._dict(warehouse="WH-1", item_code="SEED", actual_qty=0, stock_uom="Kg"),
            frappe._dict(warehouse="WH-1", item_code="HIDDEN", actual_qty=2, stock_uom="Kg"),
            frappe._dict(warehouse="WH-2", item_code="SEED", actual_qty=9, stock_uom="Kg"),
        ]
        context = frappe._dict()
        with patch.object(
            inventory_page, "get_farmer_portal_context", return_value=portal_context
        ), patch.object(
            inventory_page, "get_consistently_owned_warehouses", return_value=warehouses
        ) as owned, patch.object(frappe, "has_permission", return_value=True), patch.object(
            frappe, "get_list", side_effect=[bins, [frappe._dict(name="SEED", item_name="Seeds")]]
        ) as get_list:
            inventory_page.get_context(context)

        self.assertEqual(owned.call_args.args[0]["custom_farmer"], "FARM-001")
        self.assertEqual([row.name for row in context.warehouses], ["WH-1"])
        self.assertEqual(len(context.stock), 1)
        self.assertEqual(context.stock[0]["actual_qty"], 0)
        self.assertEqual(context.stock[0]["stock_uom"], "Kg")
        self.assertEqual(context.stock_farms, ["Farm A"])
        self.assertEqual(context.no_cache, 1)
        self.assertEqual(get_list.call_args_list[0].kwargs["filters"]["warehouse"], ["in", ["WH-1"]])
        self.assertEqual(set(get_list.call_args_list[1].kwargs["filters"]["name"][1]), {"SEED", "HIDDEN"})
        self.assertTrue(all(call.kwargs["limit_page_length"] == 0 for call in get_list.call_args_list))

    def test_inventory_does_not_query_bins_without_permission_or_warehouses(self):
        portal_context = {
            "current_user": "farmer@example.com", "current_farmer": "FARM-001",
            "farmer_name": "Farmer One", "page_title": "Inventory",
        }
        warehouse = frappe._dict(name="WH-1", custom_farm="Farm A", custom_farmer="FARM-001")
        for can_read, warehouses in [(False, {"WH-1": warehouse}), (True, {})]:
            with self.subTest(can_read=can_read, warehouses=bool(warehouses)), patch.object(
                inventory_page, "get_farmer_portal_context", return_value=portal_context
            ), patch.object(
                inventory_page, "get_consistently_owned_warehouses", return_value=warehouses
            ), patch.object(frappe, "has_permission", return_value=can_read), patch.object(
                frappe, "get_list"
            ) as get_list:
                context = frappe._dict()
                inventory_page.get_context(context)
                self.assertEqual(context.stock, [])
                self.assertEqual(context.can_view_stock, can_read)
                get_list.assert_not_called()

    def test_inventory_does_not_query_without_portal_access(self):
        with patch.object(
            inventory_page, "get_farmer_portal_context", side_effect=frappe.PermissionError
        ), patch.object(inventory_page, "get_consistently_owned_warehouses") as warehouses:
            with self.assertRaises(frappe.PermissionError):
                inventory_page.get_context(frappe._dict())
        warehouses.assert_not_called()

    def test_reports_scope_dates_and_group_harvests_by_cycle_and_unit(self):
        portal = {
            "current_user": "farmer@example.com", "current_farmer": "FARM-001",
            "farmer_name": "Farmer One", "page_title": "Reports",
        }
        cycles = [frappe._dict(status="Active"), frappe._dict(status=None)]
        harvests = [
            frappe._dict(farm="Farm A", crop_cycle="Cycle A", uom="kg", total_quantity=1.2),
            frappe._dict(farm="Farm A", crop_cycle="Cycle A", uom="kg", total_quantity=2.3),
            frappe._dict(farm="Farm A", crop_cycle="Cycle A", uom="box", total_quantity=4),
            frappe._dict(farm="Farm A", crop_cycle="Cycle B", uom=None, total_quantity=5),
            frappe._dict(farm="Farm B", crop_cycle="Cycle A", uom="kg", total_quantity=None),
        ]
        context = frappe._dict()
        with patch.object(reports_page, "get_farmer_portal_context", return_value=portal), patch.object(
            frappe.local, "form_dict", frappe._dict(from_date="2026-01-01", to_date="2026-12-31")
        ), patch.object(frappe, "has_permission", return_value=True), patch.object(
            frappe, "get_list", side_effect=[cycles, harvests, [frappe._dict(name="I")], []]
        ) as get_list:
            reports_page.get_context(context)

        self.assertEqual(context.cycle_statuses, [("Active", 1), ("Not recorded", 1)])
        self.assertEqual((context.harvest_count, context.income_count, context.expense_count), (5, 1, 0))
        groups = {(g["farm"], g["crop_cycle"], g["uom"]): g for g in context.harvest_groups}
        self.assertEqual(groups[("Farm A", "Cycle A", "kg")]["total"], Decimal("3.5"))
        self.assertEqual(groups[("Farm A", "Cycle A", "box")]["total"], Decimal("4"))
        self.assertFalse(groups[("Farm A", "Cycle B", "")]["complete"])
        self.assertFalse(groups[("Farm B", "Cycle A", "kg")]["complete"])
        self.assertEqual(context.no_cache, 1)
        date_fields = ["planting_date", "harvest_date", "income_date", "expense_date"]
        for call, date_field in zip(get_list.call_args_list, date_fields):
            filters = call.kwargs["filters"]
            self.assertIn(["farmer", "=", "FARM-001"], filters)
            self.assertIn([date_field, ">=", date(2026, 1, 1)], filters)
            self.assertIn([date_field, "<=", date(2026, 12, 31)], filters)
            self.assertEqual(call.kwargs["limit_page_length"], 0)
        self.assertIn(["docstatus", "=", 1], get_list.call_args_list[1].kwargs["filters"])

    def test_reports_distinguish_unavailable_data_from_empty_results(self):
        portal = {
            "current_user": "farmer@example.com", "current_farmer": "FARM-001",
            "farmer_name": "Farmer One", "page_title": "Reports",
        }
        with patch.object(reports_page, "get_farmer_portal_context", return_value=portal), patch.object(
            frappe.local, "form_dict", frappe._dict()
        ), patch.object(
            frappe, "has_permission", side_effect=lambda doctype, permission: doctype == "Crop Cycle"
        ), patch.object(frappe, "get_list", return_value=[]) as get_list:
            context = frappe._dict()
            reports_page.get_context(context)
        self.assertEqual(context.cycle_count, 0)
        self.assertIsNone(context.harvest_count)
        self.assertIsNone(context.income_count)
        self.assertIsNone(context.expense_count)
        get_list.assert_called_once()

    def test_reports_reject_invalid_dates_and_unauthorized_access_before_querying(self):
        portal = {
            "current_user": "farmer@example.com", "current_farmer": "FARM-001",
            "farmer_name": "Farmer One", "page_title": "Reports",
        }
        for dates in [
            {"from_date": "invalid"},
            {"from_date": "20260101"},
            {"from_date": "2026-02-01", "to_date": "2026-01-01"},
        ]:
            with self.subTest(dates=dates), patch.object(
                reports_page, "get_farmer_portal_context", return_value=portal
            ), patch.object(frappe.local, "form_dict", frappe._dict(dates)), patch.object(
                frappe, "get_list"
            ) as get_list:
                with self.assertRaises(frappe.ValidationError):
                    reports_page.get_context(frappe._dict())
                get_list.assert_not_called()
        with patch.object(
            reports_page, "get_farmer_portal_context", side_effect=frappe.PermissionError
        ), patch.object(frappe, "get_list") as get_list:
            with self.assertRaises(frappe.PermissionError):
                reports_page.get_context(frappe._dict())
            get_list.assert_not_called()

    def test_daily_work_review_excludes_ineligible_dates_and_workers(self):
        rows = [
            frappe._dict(name="A1", worker="W1", status="Active"),
            frappe._dict(name="A2", worker="W2", status="Active"),
            frappe._dict(name="A3", worker="W1", status="Completed"),
        ]
        worker = frappe._dict(name="W1", status="Active", payment_type="Daily", custom_employee="EMP-1")
        assignment = Mock(
            farmer="FARM-001", worker="W1", status="Active",
            start_date="2026-01-01", end_date="2026-12-31",
        )
        assignment.has_permission.return_value = True
        assignment.get.return_value = [
            frappe._dict(work_date="2026-06-01", completion_status="Complete", farmer_approved=0, activity_type="Planting"),
            frappe._dict(work_date="2026-06-02", completion_status="Complete", farmer_approved=1, activity_type="Weeding"),
            frappe._dict(work_date="2026-06-02", completion_status="Complete", farmer_approved=0, activity_type="Harvesting"),
            frappe._dict(work_date="2026-07-01", completion_status="Complete", farmer_approved=0, activity_type="Future"),
            frappe._dict(work_date="2026-06-03", completion_status="In Progress", farmer_approved=0, activity_type="Incomplete"),
        ]
        with patch.object(frappe, "get_list", return_value=[worker]) as get_list, patch.object(
            frappe, "get_doc", return_value=assignment
        ) as get_doc, patch.object(operations_page, "nowdate", return_value="2026-06-30"):
            result = operations_page.get_reviewable_daily_work(rows, "FARM-001")

        self.assertEqual(result, {"A1": [{"date": "2026-06-01", "tasks": ["Planting"]}]})
        self.assertEqual(get_list.call_args.kwargs["filters"]["farmer"], "FARM-001")
        get_doc.assert_called_once_with("Farm Worker Assignment", "A1")
        assignment.check_permission.assert_called_once_with("read")
        assignment.has_permission.assert_called_once_with("write")

    def test_daily_work_review_requires_current_owner_and_write_permission(self):
        rows = [
            frappe._dict(name="A1", worker="W1", status="Active"),
            frappe._dict(name="A2", worker="W1", status="Active"),
        ]
        worker = frappe._dict(name="W1", status="Active", payment_type="Daily", custom_employee="EMP-1")
        other_owner = Mock(farmer="FARM-002", worker="W1", status="Active")
        no_write = Mock(farmer="FARM-001", worker="W1", status="Active")
        no_write.has_permission.return_value = False
        with patch.object(frappe, "get_list", return_value=[worker]), patch.object(
            frappe, "get_doc", side_effect=[other_owner, no_write]
        ):
            result = operations_page.get_reviewable_daily_work(rows, "FARM-001")
        self.assertEqual(result, {})
        other_owner.get.assert_not_called()
        no_write.get.assert_not_called()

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
