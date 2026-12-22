from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_worker_costs_by_farm import agritrace_worker_costs_by_farm as report


class TestWorkerCostsByFarm(UnitTestCase):
    def test_only_complete_authorized_payroll_journals_are_included(self):
        records = [{"source_record": name} for name in ("S1", "S2", "S3", "S4")]
        visible = [
            frappe._dict(name="S1", journal_entry="J1"),
            frappe._dict(name="S2", journal_entry="J1"),
            frappe._dict(name="S3", journal_entry="J2"),
            frappe._dict(name="S4", journal_entry="J3"),
        ]
        slips = [
            frappe._dict(name=name, journal_entry=journal, payroll_entry=payroll,
                         company="C", docstatus=status)
            for name, journal, payroll, status in (
                ("S1", "J1", "P1", 1), ("S2", "J1", "P1", 1),
                ("S3", "J2", "P2", 1), ("HIDDEN", "J2", "P2", 1),
                ("S4", "J3", "P3", 2),
            )
        ]
        refs = [frappe._dict(parent=f"J{i}", reference_name=f"P{i}") for i in (1, 2, 3)]

        def get_list(doctype, **kwargs):
            return {
                "Salary Slip": visible,
                "Journal Entry": ["J1"],
                "Payroll Entry": [frappe._dict(name="P1", start_date="2026-01-01", end_date="2026-01-31")],
            }[doctype]

        with patch.object(frappe, "get_list", side_effect=get_list), patch.object(
            frappe, "get_all", side_effect=[slips, refs]
        ):
            result = report.complete_payroll_journals(records, "C")
        self.assertEqual(set(result), {"J1"})
        self.assertEqual(result["J1"].name, "P1")

    def test_costs_use_only_matching_accrual_gl_and_do_not_repeat_slips(self):
        rows = [
            {"voucher_type": "Journal Entry", "voucher_no": "J1", "allocation": "Mapped",
             "farmer": "F1", "farm": "Farm1", "cost_center": "CC", "expense": 100},
            {"voucher_type": "Journal Entry", "voucher_no": "J2", "allocation": "Mapped",
             "farmer": "F1", "farm": "Farm1", "cost_center": "CC", "expense": 90},
        ]
        with patch.object(report.ledger, "validate_filters", return_value="TZS"), patch.object(
            frappe, "has_permission", return_value=True
        ), patch.object(report.payroll, "get_payroll_records", return_value=(
            [{"source_record": "S1"}, {"source_record": "S2"}], ""
        )), patch.object(
            report, "complete_payroll_journals",
            return_value={"J1": frappe._dict(name="P1", start_date="2026-01-01", end_date="2026-01-31")},
        ), patch.object(report.ledger, "get_data", return_value=rows):
            data = report.execute({"company": "C", "from_date": "2026-01-01", "to_date": "2026-01-31"})[1]
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["expense"], 100)
        self.assertEqual(data[0]["journal_entry"], "J1")

    def test_selected_farm_reaches_payroll_for_manager_with_multiple_farms(self):
        with patch.dict(frappe.session, {"user": "manager"}), patch.object(
            frappe, "get_roles", return_value=["AgriTrace Manager"]
        ), patch.object(frappe, "get_all", return_value=["Farm1", "Farm2"]), patch.object(
            report.ledger, "validate_filters", return_value="TZS"
        ), patch.object(frappe, "has_permission", return_value=True), patch.object(
            report.payroll, "get_payroll_records", return_value=([], "")
        ) as get_payroll, patch.object(report, "complete_payroll_journals", return_value={}), patch.object(
            report.ledger, "get_data", return_value=[]
        ):
            report.execute({"company": "C", "from_date": "2026-01-01", "to_date": "2026-01-31", "farm": "Farm2"})
        self.assertEqual(get_payroll.call_args.args[0].farm, "Farm2")
