from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.stock_entry import set_plot_ownership, validate_stock_entry


class TestStockEntryPlotOwnership(UnitTestCase):
    def test_plot_supplies_farmer_and_farm_without_an_activity(self):
        doc = frappe._dict(
            custom_farm_plot="Plot-1", custom_farm="Old Farm", custom_farmer="Old Farmer",
            custom_agricultural_activity=None, from_warehouse=None, to_warehouse=None, items=[],
        )

        def get_value(doctype, name, fields, **kwargs):
            if doctype == "Farm Plot":
                return frappe._dict(farm="Farm-1", farmer="Farmer-1")
            return "Farmer-1"

        with patch.object(frappe.db, "get_value", side_effect=get_value), patch.object(
            frappe.db, "exists", return_value=True
        ):
            set_plot_ownership(doc)
            validate_stock_entry(doc)
        self.assertEqual((doc.custom_farm, doc.custom_farmer), ("Farm-1", "Farmer-1"))

    def test_invalid_or_inconsistent_plot_is_rejected(self):
        for plot in (None, frappe._dict(farm="Farm-1", farmer=None),
                     frappe._dict(farm="Farm-1", farmer="Wrong Farmer")):
            with self.subTest(plot=plot), patch.object(
                frappe.db, "get_value", side_effect=[plot, "Farmer-1"]
            ), self.assertRaises(frappe.ValidationError):
                set_plot_ownership(frappe._dict(custom_farm_plot="Plot-1"))

    def test_existing_entry_without_plot_is_not_rewritten(self):
        doc = frappe._dict(custom_farm_plot=None, custom_farm="Farm-1", custom_farmer="Farmer-1")
        with patch.object(frappe.db, "get_value") as get_value:
            set_plot_ownership(doc)
        get_value.assert_not_called()
        self.assertEqual((doc.custom_farm, doc.custom_farmer), ("Farm-1", "Farmer-1"))
