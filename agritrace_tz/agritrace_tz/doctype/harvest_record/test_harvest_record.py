# Copyright (c) 2026, aakvatech limited and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from agritrace_tz.agritrace_tz.doctype.harvest_record.harvest_record import (
    HarvestRecord,
)


# On IntegrationTestCase, the doctype test records and all
# link-field test record dependencies are recursively loaded
# Use these module variables to add/remove to/from that list
EXTRA_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]
IGNORE_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]



class IntegrationTestHarvestRecord(IntegrationTestCase):
	"""
	Integration tests for HarvestRecord.
	Use this class for testing interactions between multiple components.
	"""

	pass


class TestHarvestRecordUOM(UnitTestCase):
	def test_parent_uom_is_copied_to_detail_rows(self):
		doc = HarvestRecord(
			{
				"doctype": "Harvest Record",
				"uom": "Kg",
				"harvest_detail": [
					{"doctype": "Harvest Detail", "uom": "Bag"},
					{"doctype": "Harvest Detail"},
				],
			}
		)

		doc.validate_uom()

		self.assertEqual([row.uom for row in doc.harvest_detail], ["Kg", "Kg"])

	def test_parent_uom_is_required(self):
		doc = HarvestRecord(
			{
				"doctype": "Harvest Record",
				"harvest_detail": [{"doctype": "Harvest Detail"}],
			}
		)

		with self.assertRaises(frappe.ValidationError):
			doc.validate_uom()
