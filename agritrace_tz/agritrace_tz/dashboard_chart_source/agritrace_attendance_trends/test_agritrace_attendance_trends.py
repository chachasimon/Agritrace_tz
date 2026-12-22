from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_attendance_trends.agritrace_attendance_trends import (
    get,
)

MODULE = (
    "agritrace_tz.agritrace_tz.dashboard_chart_source.agritrace_attendance_trends."
    "agritrace_attendance_trends"
)


class TestAttendanceTrends(UnitTestCase):
    def test_chart_counts_only_reported_records_by_status_and_month(self):
        records = [
            {"attendance_date": "2026-01-03", "status": "Present"},
            {"attendance_date": "2026-01-04", "status": "Present"},
            {"attendance_date": "2026-02-01", "status": "Absent"},
        ]
        with (
            patch(f"{MODULE}.prepare_filters", return_value=frappe._dict(from_date="2026-01-01", to_date="2026-02-28")),
            patch(f"{MODULE}.execute", return_value=([], records, None)),
        ):
            result = get()
        self.assertEqual(result["labels"], ["2026-01", "2026-02"])
        self.assertEqual(result["datasets"], [
            {"name": "Absent", "values": [0, 1]},
            {"name": "Present", "values": [2, 0]},
        ])
