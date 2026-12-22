from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_input_consumption.agritrace_input_consumption import (
    execute,
    get_data,
)

MODULE = "agritrace_tz.agritrace_tz.report.agritrace_input_consumption.agritrace_input_consumption"


class TestInputConsumption(UnitTestCase):
    def setUp(self):
        self.row = {
            "voucher_type": "Stock Entry", "voucher_no": "SE-1", "out_qty": -3,
            "posting_datetime": "2026-01-03 12:00:00", "farmer": "F1", "farm": "Farm-1",
            "warehouse": "WH1", "item_code": "Seed", "stock_uom": "Kg",
            "value_change": -30, "currency": "TZS", "stock_ledger_entry": "SLE-1",
        }
        self.entry = frappe._dict(name="SE-1", custom_agricultural_activity="ACT-1")
        self.activity = frappe._dict(
            name="ACT-1", farmer="F1", farm="Farm-1", crop_cycle="C1", custom_stock_entry="SE-1"
        )

    def test_only_linked_submitted_activity_issues_count_once(self):
        with patch.object(frappe, "get_list", side_effect=[[self.entry], [self.activity]]) as get_list:
            rows = get_data([self.row, {**self.row, "voucher_no": "SE-HIDDEN", "stock_ledger_entry": "SLE-2"}])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["quantity"], 3)
        self.assertEqual(rows[0]["value"], 30)
        self.assertEqual(rows[0]["activity"], "ACT-1")
        self.assertEqual(get_list.call_args_list[0].kwargs["filters"]["docstatus"], 1)
        self.assertEqual(get_list.call_args_list[0].kwargs["filters"]["purpose"], "Material Issue")
        self.assertEqual(get_list.call_args_list[1].kwargs["filters"]["docstatus"], 1)

    def test_broken_backlink_and_non_outgoing_movements_are_not_counted(self):
        self.activity.custom_stock_entry = "OTHER"
        with patch.object(frappe, "get_list", side_effect=[[self.entry], [self.activity]]):
            self.assertEqual(get_data([self.row]), [])
        self.activity.custom_stock_entry = "SE-1"
        with patch.object(frappe, "get_list", side_effect=[[self.entry], [self.activity]]):
            self.assertEqual(get_data([{**self.row, "out_qty": 0}]), [])

    def test_mismatched_farm_fails_instead_of_attributing_consumption(self):
        self.activity.farm = "Farm-2"
        with (
            patch.object(frappe, "get_list", side_effect=[[self.entry], [self.activity]]),
            self.assertRaises(frappe.ValidationError),
        ):
            get_data([self.row])

    def test_report_forces_input_classification(self):
        with (
            patch(f"{MODULE}.stock_movement", return_value=([], [], "")) as movement,
            patch(f"{MODULE}.get_data", return_value=[]),
        ):
            execute({"classification": "Harvested Produce"})
        self.assertEqual(movement.call_args.args[0].classification, "Agricultural Input")
