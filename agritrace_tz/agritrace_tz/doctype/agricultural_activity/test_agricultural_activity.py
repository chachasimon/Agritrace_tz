# Copyright (c) 2026, aakvatech limited and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.doctype.agricultural_activity.agricultural_activity import (
    AgriculturalActivity,
)

class TestAgriculturalActivityFixedWage(UnitTestCase):

	def test_fixed_period_workers_do_not_earn_activity_wages(self):
		for payment_type in ("Weekly", "Monthly"):
			with self.subTest(payment_type=payment_type):
				activity = frappe.new_doc("Agricultural Activity")
				activity.farmer = "Farmer 1"
				activity.farm = "Farm 1"
				activity.farm_plot = "Plot 1"
				activity.crop_cycle = "Crop Cycle 1"
				activity.activity_date = "2026-12-10"
				activity.select_lplq = "Completed"

				worker_row = frappe._dict(
					worker_name="Worker 1",
					hours_worked=8,
					wages=500,
				)
				activity.activity_worker = [worker_row]
				worker = frappe._dict(
					farmer="Farmer 1",
					status="Active",
					payment_type=payment_type,
					default_wage=1000,
				)

				def get_value(doctype, *args, **kwargs):
					if doctype == "Farm Plot":
						return "Acre"
					if doctype == "Farm Worker":
						return worker

				assignments = [
					frappe._dict(
						name="Assignment 1",
						plot=None,
						crop_cycle=None,
						start_date="2026-12-01",
						end_date="2026-12-31",
					)
				]

				with (
					patch.object(frappe.db, "get_value", side_effect=get_value),
					patch.object(frappe, "get_all", return_value=assignments),
				):
					AgriculturalActivity.validate_activity_workers(activity)

				self.assertEqual(worker_row.wages, 0)
