from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_low_stock.agritrace_low_stock import execute

MODULE = "agritrace_tz.agritrace_tz.report.agritrace_low_stock.agritrace_low_stock"


class TestLowStock(UnitTestCase):
    def test_scopes_existing_bins_and_does_not_invent_thresholds(self):
        fields = [
            "warehouse", "item_code", "stock_uom", "actual_qty", "projected_qty",
            "re_order_level", "re_order_qty", "shortage_qty", "reserved_qty", "ordered_qty",
        ]
        columns = [{"fieldname": field} for field in fields]
        stocks = [
            ["WH1", "LOW", "Kg", 9, 3, 5, 10, 2, 6, 0],
            ["WH1", "UNKNOWN", "Kg", 0, 0, 0, 0, 0, 0, 0],
            ["WH1", "ENOUGH", "Kg", 10, 10, 5, 5, 0, 0, 0],
            ["WH1", "GROUP", "Kg", 0, 0, 5, 5, 5, 0, 0],
            ["WH1", "DUPLICATE", "Kg", 0, 0, 5, 5, 5, 0, 0],
            ["WH1", "ORDERED", "Kg", 0, 10, 5, 5, 0, 0, 10],
            ["WH2", "FOREIGN", "Kg", 0, 0, 5, 5, 5, 0, 0],
        ]
        warehouse = frappe._dict(name="WH1", custom_farmer="F1", custom_farm="FARM1")
        items = {name: frappe._dict(item_group="INPUT") for name in ("LOW", "UNKNOWN", "ENOUGH", "GROUP", "DUPLICATE", "ORDERED")}
        rules = [
            frappe._dict(parent=name, warehouse="WH1", warehouse_group=group)
            for name, group in (("LOW", None), ("ENOUGH", None), ("ORDERED", None), ("GROUP", "GROUP-WH"),
                                ("DUPLICATE", None), ("DUPLICATE", None))
        ]
        with (
            patch(f"{MODULE}.validate_stock_filters"),
            patch(f"{MODULE}.get_owned_warehouses", return_value={"WH1": warehouse}),
            patch(f"{MODULE}.stock_projected_qty", return_value=(columns, stocks)),
            patch(f"{MODULE}.get_item_classifications", return_value=(items, {"INPUT": "Agricultural Input"})),
            patch.object(frappe, "get_all", return_value=rules),
        ):
            _, rows, message = execute({"company": "C1"})
        self.assertEqual([row["item_code"] for row in rows], ["LOW", "UNKNOWN", "GROUP", "DUPLICATE", "ORDERED"])
        self.assertEqual(rows[0]["shortage_qty"], 2)
        self.assertEqual(rows[0]["reserved_qty"], 6)
        self.assertIsNone(rows[1]["reorder_level"])
        self.assertIsNone(rows[1]["shortage_qty"])
        self.assertIsNone(rows[2]["shortage_qty"])
        self.assertIsNone(rows[3]["shortage_qty"])
        self.assertEqual(rows[4]["stock_status"], "Zero stock")
        self.assertEqual(rows[4]["status"], "At or above reorder level")
        self.assertEqual(rows[4]["ordered_qty"], 10)
        self.assertIn("Only existing stock bins", message)

    def test_empty_warehouse_scope_does_not_call_standard_report(self):
        with (
            patch(f"{MODULE}.validate_stock_filters"),
            patch(f"{MODULE}.get_owned_warehouses", return_value={}),
            patch(f"{MODULE}.stock_projected_qty") as projected,
        ):
            self.assertEqual(execute({"company": "C1"})[1], [])
            projected.assert_not_called()
