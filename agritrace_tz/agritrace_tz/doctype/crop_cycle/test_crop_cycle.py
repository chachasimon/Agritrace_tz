# Copyright (c) 2026, aakvatech limited and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from agritrace_tz.agritrace_tz.doctype.crop_cycle.crop_cycle import CropCycle


# On IntegrationTestCase, the doctype test records and all
# link-field test record dependencies are recursively loaded
# Use these module variables to add/remove to/from that list
EXTRA_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]
IGNORE_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]



class IntegrationTestCropCycle(IntegrationTestCase):
	"""
	Integration tests for CropCycle.
	Use this class for testing interactions between multiple components.
	"""

	pass


class TestMeasuredCultivatedArea(UnitTestCase):
    def test_area_is_optional_and_accepts_a_positive_measurement(self):
        CropCycle.validate_cultivated_area(frappe._dict())
        CropCycle.validate_cultivated_area(
            frappe._dict(cultivated_area=2.5, cultivated_area_unit="Acre")
        )

    def test_incomplete_or_invalid_area_is_rejected(self):
        values = [
            {"cultivated_area": 2},
            {"cultivated_area_unit": "Acre"},
            {"cultivated_area": -1, "cultivated_area_unit": "Acre"},
            {"cultivated_area": float("inf"), "cultivated_area_unit": "Acre"},
            {"cultivated_area": 1, "cultivated_area_unit": "Square Metre"},
        ]
        for value in values:
            with self.subTest(value=value), self.assertRaises(frappe.ValidationError):
                CropCycle.validate_cultivated_area(frappe._dict(value))
