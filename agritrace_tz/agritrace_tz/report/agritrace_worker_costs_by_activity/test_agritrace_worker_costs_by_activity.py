from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_worker_costs_by_activity import agritrace_worker_costs_by_activity as report


class TestWorkerCostsByActivity(UnitTestCase):
    def test_activity_rows_do_not_infer_payroll_amounts(self):
        def get_list(doctype, **kwargs):
            return {
                "Agricultural Activity": [frappe._dict(
                    name="A1", activity_date="2026-01-03", activity_type="Planting", farmer="F1", farm="Farm1"
                )],
                "Farm": [frappe._dict(name="Farm1", farmer="F1")],
                "Farm Worker": [frappe._dict(name="W1", farmer="F1"), frappe._dict(name="W2", farmer="F2")],
            }[doctype]

        children = [
            frappe._dict(parent="A1", worker_name="W1", hours_worked=4, idx=1),
            frappe._dict(parent="A1", worker_name="W2", hours_worked=3, idx=2),
        ]
        with patch.object(frappe, "get_list", side_effect=get_list), patch.object(
            frappe, "get_all", return_value=children
        ):
            rows = report.get_data(frappe._dict(from_date="2026-01-01", to_date="2026-01-31"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["worker"], "W1")
        self.assertEqual(rows[0]["hours"], 4)
        self.assertIsNone(rows[0]["payroll_cost"])
