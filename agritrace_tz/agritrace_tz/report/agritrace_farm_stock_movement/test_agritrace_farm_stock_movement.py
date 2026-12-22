from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_farm_stock_movement.agritrace_farm_stock_movement import (
    execute,
    get_data,
)

MODULE = "agritrace_tz.agritrace_tz.report.agritrace_farm_stock_movement.agritrace_farm_stock_movement"


class TestFarmStockMovement(UnitTestCase):
    def test_scopes_standard_ledger_and_rejects_conflicting_or_inaccessible_vouchers(self):
        warehouses = {"WH1": frappe._dict(name="WH1", custom_farm="Farm-1", custom_farmer="F1")}
        base = {
            "date": "2026-01-03 12:00:00", "warehouse": "WH1", "item_code": "ITEM1",
            "stock_uom": "Kg", "in_qty": 5, "out_qty": 0, "stock_value_difference": 20,
            "voucher_type": "Stock Entry",
        }
        entries = [
            {"item_code": "'Opening'", "warehouse": "WH1"},
            {**base, "voucher_no": "SE-1", "stock_ledger_entry": "SLE-1"},
            {**base, "voucher_no": "SE-2", "stock_ledger_entry": "SLE-2"},
            {**base, "voucher_no": "SE-3", "stock_ledger_entry": "SLE-3"},
            {**base, "warehouse": "WH2", "voucher_no": "SE-1", "stock_ledger_entry": "SLE-4"},
        ]
        vouchers = {
            ("Stock Entry", "SE-1"): frappe._dict(custom_farmer="F1", custom_farm="Farm-1"),
            ("Stock Entry", "SE-2"): frappe._dict(custom_farmer="F2", custom_farm="Farm-2"),
        }
        filters = frappe._dict(company="C1", from_date="2026-01-01", to_date="2026-01-31", classification="Agricultural Input")
        with (
            patch(f"{MODULE}.stock_ledger", return_value=([], entries)) as stock,
            patch(f"{MODULE}.get_item_classifications", return_value=(
                {"ITEM1": frappe._dict(name="ITEM1", item_group="Seeds")},
                {"Seeds": "Agricultural Input"},
            )),
            patch(f"{MODULE}.get_accessible_vouchers", return_value=vouchers),
            patch.object(frappe.db, "get_value", return_value="TZS"),
        ):
            rows = get_data(filters, warehouses)
        self.assertEqual([row["stock_ledger_entry"] for row in rows], ["SLE-1"])
        self.assertEqual(rows[0]["in_qty"], 5)
        self.assertEqual(rows[0]["currency"], "TZS")
        self.assertEqual(stock.call_args.args[0].warehouse, ["WH1"])
        self.assertEqual(stock.call_args.args[0].from_date, "2026-01-01")

    def test_invalid_dates_and_empty_warehouses_do_not_run_ledger(self):
        with (
            patch(f"{MODULE}.validate_stock_filters"),
            patch(f"{MODULE}.get_owned_warehouses", return_value={}),
            patch(f"{MODULE}.stock_ledger") as stock,
        ):
            with self.assertRaises(frappe.ValidationError):
                execute({"company": "C1", "from_date": "2026-02-01", "to_date": "2026-01-01"})
            self.assertEqual(execute({"company": "C1", "from_date": "2026-01-01", "to_date": "2026-02-01"})[1], [])
        stock.assert_not_called()

    def test_farmer_direct_access_is_rejected(self):
        with patch(
            "agritrace_tz.agritrace_tz.report.agritrace_farm_inventory_valuation.agritrace_farm_inventory_valuation.is_privileged_user",
            return_value=False,
        ):
            with self.assertRaises(frappe.ValidationError):
                execute({"company": "C1", "from_date": "2026-01-01", "to_date": "2026-02-01"})
