from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_reporting_charts import agritrace_reporting_charts as charts


class TestReportingCharts(UnitTestCase):
    def test_yield_comparison_uses_one_crop_unit_and_weighted_area(self):
        rows = [
            {"farm": "Farm A", "crop_cycle": "C1", "crop": "Maize", "yield": 10,
             "yield_unit": "Kg / Acre", "harvested": 10, "area": 1},
            {"farm": "Farm A", "crop_cycle": "C2", "crop": "Maize", "yield": 20,
             "yield_unit": "Kg / Acre", "harvested": 60, "area": 3},
            {"farm": "Farm B", "crop_cycle": "C3", "crop": "Maize", "yield": None,
             "yield_unit": None, "harvested": 100, "area": None},
        ]
        with patch.object(charts.agritrace_crop_yield, "execute", return_value=([], rows)):
            result = charts.yield_chart({}, "AgriTrace Farm Productivity Comparison")
            self.assertEqual(result["labels"], ["Farm A"])
            self.assertEqual(result["datasets"][0]["values"], [17.5])
            rows[1]["yield_unit"] = "Kg / Hectare"
            self.assertEqual(charts.yield_chart({}, "AgriTrace Crop Cycle Performance")["labels"], [])
            rows[1]["yield_unit"] = "Kg / Acre"
            rows[1]["crop"] = "Beans"
            self.assertEqual(charts.yield_chart({}, "AgriTrace Farm Productivity Comparison")["labels"], [])

    def test_outstanding_payroll_omits_unknown_and_zero_balances(self):
        rows = [
            {"worker": "A", "currency": "TZS", "outstanding": 30},
            {"worker": "B", "currency": "TZS", "outstanding": None},
            {"worker": "C", "currency": "TZS", "outstanding": 0},
        ]
        with patch.object(charts.agritrace_worker_payment_summary, "execute", return_value=([], rows)):
            result = charts.outstanding_chart(frappe._dict())
        self.assertEqual(result["labels"], ["A"])
        self.assertEqual(result["datasets"][0]["values"], [30])

    def test_low_stock_counts_statuses_without_adding_incompatible_units(self):
        rows = [
            {"status": "Below reorder level", "stock_status": "Zero stock"},
            {"status": "Reorder settings missing or zero", "stock_status": "Stock on hand"},
            {"status": "Group warehouse rule not assessed", "stock_status": "Zero stock"},
        ]
        with patch.object(charts.agritrace_low_stock, "execute", return_value=([], rows)):
            result = charts.low_stock_chart({})
        counts = dict(zip(result["labels"], result["datasets"][0]["values"]))
        self.assertEqual(counts["Below reorder level"], 1)
        self.assertEqual(counts["Reorder settings missing or zero"], 1)
        self.assertEqual(counts["Reorder rules require review"], 1)
        self.assertEqual(counts["Zero actual stock (overlaps)"], 2)

    def test_low_stock_chart_uses_default_company(self):
        filters = frappe._dict()
        with patch.object(charts, "prepare_filters", return_value=filters), patch.object(
            frappe.defaults, "get_user_default", return_value="C"
        ), patch.object(charts, "low_stock_chart", return_value={"labels": [], "datasets": []}) as low:
            charts.get(chart_name="AgriTrace Low Stock Indicators")
        self.assertEqual(low.call_args.args[0].company, "C")

    def test_monthly_sales_uses_income_ledger_once_including_returns(self):
        entries = [
            frappe._dict(posting_date="2026-01-03", debit=0, credit=100),
            frappe._dict(posting_date="2026-01-04", debit=20, credit=0),
            frappe._dict(posting_date="2026-02-01", debit=0, credit=40),
        ]
        filters = {"company": "C", "from_date": "2026-01-01", "to_date": "2026-02-28"}
        with patch.object(charts, "prepare_filters", return_value=frappe._dict(filters)), patch.object(
            charts.agritrace_farm_ledger_allocation, "validate_filters", return_value="TZS"
        ), patch.object(charts, "sales_income_entries", return_value=entries):
            result = charts.get(chart_name="AgriTrace Monthly Sales Revenue", filters=filters)
        self.assertEqual(result["labels"], ["2026-01", "2026-02"])
        self.assertEqual(result["datasets"][0]["values"], [80, 40])

    def test_profitability_omits_unallocated_balances(self):
        rows = [
            {"farm": "A", "surplus": 10},
            {"farm": None, "surplus": 100},
        ]
        filters = frappe._dict(company="C", from_date="2026-01-01", to_date="2026-12-31")
        with patch.object(charts, "prepare_filters", return_value=filters), patch.object(
            charts.agritrace_farm_ledger_allocation, "validate_filters", return_value="TZS"
        ), patch.object(charts.agritrace_farm_profitability, "execute", return_value=([], rows)):
            result = charts.get(chart_name="AgriTrace Farm Profitability Chart", filters=filters)
        self.assertEqual(result["labels"], ["A"])
        self.assertEqual(result["datasets"][0]["values"], [10])

    def test_payroll_cost_chart_excludes_unallocated_and_sums_accruals(self):
        rows = [
            {"farm": "A", "expense": 100}, {"farm": "A", "expense": 20},
            {"farm": None, "expense": 500},
        ]
        filters = frappe._dict(company="C", from_date="2026-01-01", to_date="2026-12-31")
        with patch.object(charts, "prepare_filters", return_value=filters), patch.object(
            charts.agritrace_farm_ledger_allocation, "validate_filters", return_value="TZS"
        ), patch.object(charts.agritrace_worker_costs_by_farm, "execute", return_value=([], rows)):
            result = charts.get(chart_name="AgriTrace Worker Costs by Farm", filters=filters)
        self.assertEqual(result["labels"], ["A"])
        self.assertEqual(result["datasets"][0]["values"], [120])
