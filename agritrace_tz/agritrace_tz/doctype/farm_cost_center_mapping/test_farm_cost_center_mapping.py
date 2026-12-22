from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.doctype.farm_cost_center_mapping.farm_cost_center_mapping import (
    validate_mapping,
)
from agritrace_tz.agritrace_tz.permission import (
    get_farm_cost_center_mapping_query,
    has_farmer_permission,
)


class TestFarmCostCenterMapping(UnitTestCase):
    def setUp(self):
        self.mapping = frappe._dict(
            name="MAP-1",
            company="Company-1",
            cost_center="CC-1",
            farm="Farm-1",
            valid_from="2026-01-01",
            valid_to="2026-12-31",
            docstatus=1,
        )

    def test_submitted_mapping_locks_center_and_checks_inclusive_overlap(self):
        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", side_effect=[frappe._dict(company="Company-1", is_group=0), "Farmer-1"]),
            patch.object(frappe.db, "sql", side_effect=[[("CC-1",)], []]) as sql,
        ):
            validate_mapping(self.mapping)

        self.assertIn("FOR UPDATE", sql.call_args_list[0].args[0])
        query = sql.call_args_list[1].args[0]
        self.assertIn("valid_to >= %(valid_from)s", query)
        self.assertIn("valid_from <= %(valid_to)s", query)
        self.assertIn("FOR UPDATE", query)

    def test_submitted_overlapping_mapping_is_rejected(self):
        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", side_effect=[frappe._dict(company="Company-1", is_group=0), "Farmer-1"]),
            patch.object(frappe.db, "sql", side_effect=[[("CC-1",)], [("MAP-OTHER",)]]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_mapping(self.mapping)

    def test_group_or_wrong_company_cost_center_is_rejected(self):
        for center in (
            frappe._dict(company="Other", is_group=0),
            frappe._dict(company="Company-1", is_group=1),
        ):
            with (
                patch.object(frappe, "has_permission", return_value=True),
                patch.object(frappe.db, "get_value", return_value=center),
            ):
                with self.assertRaises(frappe.ValidationError):
                    validate_mapping(self.mapping)

    def test_invalid_date_range_and_inaccessible_farm_are_rejected(self):
        self.mapping.valid_to = "2025-12-31"
        with self.assertRaises(frappe.ValidationError):
            validate_mapping(self.mapping)

        self.mapping.valid_to = None
        with patch.object(frappe, "has_permission", side_effect=[True, True, False]):
            with self.assertRaises(frappe.PermissionError):
                validate_mapping(self.mapping)

    def test_draft_does_not_lock_or_check_submitted_overlap(self):
        self.mapping.docstatus = 0
        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", side_effect=[frappe._dict(company="Company-1", is_group=0), "Farmer-1"]),
            patch.object(frappe.db, "sql") as sql,
        ):
            validate_mapping(self.mapping)
        sql.assert_not_called()

    def test_crop_cycle_must_belong_to_mapped_farm(self):
        self.mapping.crop_cycle = "Cycle-1"
        self.mapping.docstatus = 0
        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", side_effect=[
                frappe._dict(company="Company-1", is_group=0),
                "Farmer-1",
                frappe._dict(farm="Other Farm", farmer="Farmer-1"),
            ]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_mapping(self.mapping)

    def test_farmer_with_accounting_role_remains_scoped_to_own_farm(self):
        doc = frappe._dict(doctype="Farm Cost Center Mapping", farm="Other Farm")
        doc.is_new = lambda: False
        with (
            patch("agritrace_tz.agritrace_tz.permission.is_privileged_user", return_value=False),
            patch("agritrace_tz.agritrace_tz.permission.get_linked_farmer", return_value="Farmer-1"),
            patch("agritrace_tz.agritrace_tz.permission.get_ownership_fields", return_value=(None, "farm")),
            patch("agritrace_tz.agritrace_tz.permission.get_document_farmer", return_value="Farmer-2"),
            patch.object(frappe, "get_roles", return_value=["Farmer", "Accounts Manager"]),
        ):
            query = get_farm_cost_center_mapping_query("farmer@example.com")
            self.assertIn("`tabFarm Cost Center Mapping`.`farm`", query)
            self.assertIn("Farmer-1", query)
            self.assertFalse(has_farmer_permission(doc, "farmer@example.com", "read"))
