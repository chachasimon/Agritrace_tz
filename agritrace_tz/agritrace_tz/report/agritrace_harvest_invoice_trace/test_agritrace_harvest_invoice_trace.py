from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_harvest_invoice_trace.agritrace_harvest_invoice_trace import (
    get_data,
)


class TestHarvestInvoiceTrace(UnitTestCase):
    def test_invoices_and_returns_are_counted_once_without_mixing_units(self):
        source = [["H1", "F1", "Farm1", "C1", "2026-01-01", "A", 10, "Kg", 10, "Maize", "S1"]]
        harvest = frappe._dict(name="H1", farmer="F1", farm="Farm1", crop_cycle="C1", harvest_date="2026-01-01", total_quantity=10, uom="Kg")
        invoice = frappe._dict(name="SI1", custom_farmer="F1", custom_farm="Farm1")
        items = [
            frappe._dict(parent="SI1", custom_harvest_record="H1", stock_uom="Kg", stock_qty=8),
            frappe._dict(parent="SI1", custom_harvest_record="H1", stock_uom="Kg", stock_qty=-2),
            frappe._dict(parent="SI1", custom_harvest_record="H1", stock_uom="Bag", stock_qty=1),
        ]
        with (
            patch("agritrace_tz.agritrace_tz.report.agritrace_harvest_invoice_trace.agritrace_harvest_invoice_trace.get_harvest_rows", return_value=source),
            patch.object(frappe, "get_list", side_effect=[[harvest], [invoice]]) as get_list,
            patch.object(frappe.db, "sql", return_value=items),
        ):
            result = get_data(frappe._dict())
        self.assertEqual(get_list.call_args_list[1].kwargs["filters"]["docstatus"], 1)
        self.assertEqual([row["invoiced"] for row in result], [1, 6])
        self.assertEqual([row["harvested"] for row in result], [10, None])

    def test_invoice_ownership_mismatch_is_rejected(self):
        source = [["H1", "F1", "Farm1", "C1", "2026-01-01", "A", 10, "Kg", 10, "Maize", "S1"]]
        harvest = frappe._dict(name="H1", farmer="F1", farm="Farm1")
        invoice = frappe._dict(name="SI1", custom_farmer="F2", custom_farm="Farm2")
        item = frappe._dict(parent="SI1", custom_harvest_record="H1", stock_uom="Kg", stock_qty=1)
        with (
            patch("agritrace_tz.agritrace_tz.report.agritrace_harvest_invoice_trace.agritrace_harvest_invoice_trace.get_harvest_rows", return_value=source),
            patch.object(frappe, "get_list", side_effect=[[harvest], [invoice]]),
            patch.object(frappe.db, "sql", return_value=[item]),
            self.assertRaises(frappe.ValidationError),
        ):
            get_data(frappe._dict())
