from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_worker_attendance.agritrace_worker_attendance import (
    execute,
    get_data,
)

MODULE = (
    "agritrace_tz.agritrace_tz.report.agritrace_worker_attendance."
    "agritrace_worker_attendance"
)


class TestWorkerAttendance(UnitTestCase):
    def setUp(self):
        self.filters = frappe._dict(
            from_date="2026-01-01", to_date="2026-01-31", farmer="Farmer-1"
        )

    def test_only_accessible_submitted_attendance_for_consistent_workers_is_returned(self):
        workers = [
            frappe._dict(name="W1", farmer="Farmer-1", custom_farm="Farm-1", custom_employee="E1"),
            frappe._dict(name="W2", farmer="Farmer-1", custom_farm="Farm-2", custom_employee="E2"),
        ]
        farms = [
            frappe._dict(name="Farm-1", farmer="Farmer-1"),
            frappe._dict(name="Farm-2", farmer="Farmer-2"),
        ]
        records = [
            frappe._dict(name="A1", employee="E1", attendance_date="2026-01-02", status="Present", working_hours=8),
            frappe._dict(name="A2", employee="E2", attendance_date="2026-01-02", status="Absent", working_hours=0),
        ]
        with patch.object(frappe, "get_list", side_effect=[workers, farms, records]) as get_list:
            rows = get_data(self.filters)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["attendance"], "A1")
        self.assertEqual(rows[0]["farm"], "Farm-1")
        attendance_filters = get_list.call_args_list[2].kwargs["filters"]
        self.assertEqual(attendance_filters["docstatus"], 1)
        self.assertEqual(attendance_filters["employee"], ["in", ["E1"]])
        self.assertEqual(attendance_filters["attendance_date"], ["between", ["2026-01-01", "2026-01-31"]])

    def test_duplicate_employee_links_fail_instead_of_double_counting(self):
        workers = [
            frappe._dict(name="W1", farmer="Farmer-1", custom_farm="Farm-1", custom_employee="E1"),
            frappe._dict(name="W2", farmer="Farmer-1", custom_farm="Farm-1", custom_employee="E1"),
        ]
        farms = [frappe._dict(name="Farm-1", farmer="Farmer-1")]
        with patch.object(frappe, "get_list", side_effect=[workers, farms]):
            with self.assertRaises(frappe.ValidationError):
                get_data(self.filters)

    def test_empty_worker_set_does_not_query_all_attendance(self):
        with patch.object(frappe, "get_list", return_value=[]) as get_list:
            self.assertEqual(get_data(self.filters), [])
        self.assertEqual(get_list.call_count, 1)

    def test_dates_and_direct_access_are_enforced(self):
        with patch(f"{MODULE}.is_privileged_user", return_value=False):
            with self.assertRaises(frappe.ValidationError):
                execute(self.filters)
        with (
            patch(f"{MODULE}.is_privileged_user", return_value=True),
            patch.object(frappe, "has_permission", return_value=True),
        ):
            with self.assertRaises(frappe.ValidationError):
                execute({"from_date": "2026-02-01", "to_date": "2026-01-01"})
