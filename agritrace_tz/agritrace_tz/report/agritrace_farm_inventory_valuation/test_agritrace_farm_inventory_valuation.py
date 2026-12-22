from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_farm_inventory_valuation.agritrace_farm_inventory_valuation import (
    execute,
)

MODULE = (
    "agritrace_tz.agritrace_tz.report.agritrace_farm_inventory_valuation."
    "agritrace_farm_inventory_valuation"
)


class TestFarmInventoryValuation(UnitTestCase):
    def test_uses_stock_balance_and_excludes_inaccessible_or_mismatched_records(self):
        warehouses = [
            frappe._dict(name="Warehouse-1", custom_farm="Farm-1", custom_farmer="Farmer-1"),
            frappe._dict(name="Warehouse-2", custom_farm="Farm-2", custom_farmer="Farmer-1"),
        ]
        farms = [
            frappe._dict(name="Farm-1", farmer="Farmer-1"),
            frappe._dict(name="Farm-2", farmer="Farmer-2"),
        ]
        balances = [
            frappe._dict(warehouse="Warehouse-1", item_code="ITEM-1", item_name="Seed", stock_uom="Kg", bal_qty=12, bal_val=120),
            frappe._dict(warehouse="Warehouse-2", item_code="ITEM-1", bal_qty=30, bal_val=300),
            frappe._dict(warehouse="Warehouse-1", item_code="ITEM-2", bal_qty=20, bal_val=200),
        ]
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe, "get_list", side_effect=[
                warehouses,
                farms,
                [frappe._dict(name="ITEM-1", item_group="Seeds")],
                [frappe._dict(name="Seeds", custom_agritrace_inventory_classification="Agricultural Input")],
            ]),
            patch.object(frappe.db, "get_value", return_value="TZS"),
            patch(f"{MODULE}.stock_balance", return_value=([], balances)) as stock,
        ):
            _, rows, message = execute({
                "company": "Company-1",
                "to_date": "2026-12-01",
                "farmer": "Farmer-1",
            })

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["farmer"], "Farmer-1")
        self.assertEqual(rows[0]["balance_qty"], 12)
        self.assertEqual(rows[0]["balance_value"], 120)
        self.assertEqual(rows[0]["currency"], "TZS")
        self.assertEqual(rows[0]["classification"], "Agricultural Input")
        stock_filters = stock.call_args.args[0]
        self.assertEqual(stock_filters.warehouse, ["Warehouse-1"])
        self.assertEqual(stock_filters.to_date, "2026-12-01")
        self.assertEqual(stock_filters.from_date, "2026-12-01")
        self.assertIn("without inheriting", message)

    def test_classification_filters_exact_groups_and_preserves_unknowns(self):
        warehouses = [frappe._dict(name="WH-1", custom_farm="Farm-1", custom_farmer="Farmer-1")]
        farms = [frappe._dict(name="Farm-1", farmer="Farmer-1")]
        items = [
            frappe._dict(name="SEED", item_group="Seeds"),
            frappe._dict(name="CROP", item_group="Produce"),
            frappe._dict(name="OTHER", item_group="Unconfigured"),
            frappe._dict(name="HIDDEN", item_group="Inaccessible"),
        ]
        groups = [
            frappe._dict(name="Seeds", custom_agritrace_inventory_classification="Agricultural Input"),
            frappe._dict(name="Produce", custom_agritrace_inventory_classification="Harvested Produce"),
            frappe._dict(name="Unconfigured", custom_agritrace_inventory_classification=None),
        ]
        balances = [frappe._dict(warehouse="WH-1", item_code=item.name) for item in items]
        def run(classification=None):
            with (
                patch(f"{MODULE}.is_privileged_user", return_value=True),
                patch.object(frappe, "has_permission", return_value=True),
                patch.object(frappe, "get_list", side_effect=[warehouses, farms, items, groups]),
                patch.object(frappe.db, "get_value", return_value="TZS"),
                patch(f"{MODULE}.stock_balance", return_value=([], balances)),
            ):
                return execute({"company": "C1", "to_date": "2026-01-01", "classification": classification})[1]

        rows = run()
        self.assertEqual(
            {row["item_code"]: row["classification"] for row in rows},
            {"SEED": "Agricultural Input", "CROP": "Harvested Produce",
             "OTHER": "Unclassified", "HIDDEN": "Classification unavailable"},
        )
        self.assertEqual([row["item_code"] for row in run("Harvested Produce")], ["CROP"])
        self.assertEqual([row["item_code"] for row in run("Unclassified")], ["OTHER"])

    def test_invalid_classification_filter_is_rejected(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=True):
            with self.assertRaises(frappe.ValidationError):
                execute({"company": "C1", "to_date": "2026-01-01", "classification": "Invalid"})

    def test_no_owned_warehouses_does_not_run_unfiltered_stock_report(self):
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe, "get_list", return_value=[]),
            patch(f"{MODULE}.stock_balance") as stock,
        ):
            _, rows, _ = execute({"company": "Company-1", "to_date": "2026-12-01"})

        self.assertEqual(rows, [])
        stock.assert_not_called()

    def test_unauthorized_user_cannot_execute_directly(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                execute({"company": "Company-1", "to_date": "2026-12-01"})

    def test_stock_report_permission_is_required(self):
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch.object(frappe, "has_permission", side_effect=[True, False]),
        ):
            with self.assertRaises(frappe.PermissionError):
                execute({"company": "Company-1", "to_date": "2026-12-01"})
