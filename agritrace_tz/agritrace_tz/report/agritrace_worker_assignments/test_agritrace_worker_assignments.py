from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_worker_assignments.agritrace_worker_assignments import (
    execute,
)

MODULE = (
    "agritrace_tz.agritrace_tz.report.agritrace_worker_assignments."
    "agritrace_worker_assignments"
)


class TestWorkerAssignments(UnitTestCase):
    def test_scoped_filters_and_start_dates_are_passed_to_permission_aware_query(self):
        assignments = [frappe._dict(name="A1", farmer="F1", farm="Farm-1", worker="W1")]
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe, "get_list", return_value=assignments) as get_list,
        ):
            _, rows, message = execute({
                "farmer": "F1",
                "farm": "Farm-1",
                "worker": "W1",
                "status": "Active",
                "from_date": "2026-01-01",
                "to_date": "2026-12-31",
            })

        self.assertEqual(rows, assignments)
        self.assertEqual(get_list.call_args.kwargs["filters"], [
            ["farmer", "=", "F1"],
            ["farm", "=", "Farm-1"],
            ["worker", "=", "W1"],
            ["status", "=", "Active"],
            ["start_date", ">=", "2026-01-01"],
            ["start_date", "<=", "2026-12-31"],
        ])
        self.assertIn("not attendance or payment dates", message)

    def test_invalid_date_range_is_rejected(self):
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe, "get_list") as get_list,
        ):
            with self.assertRaises(frappe.ValidationError):
                execute({"from_date": "2026-12-31", "to_date": "2026-01-01"})
        get_list.assert_not_called()

    def test_farmer_direct_execution_is_rejected(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                execute()
