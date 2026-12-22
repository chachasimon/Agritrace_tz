from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.doctype.farm_budget_account_mapping.farm_budget_account_mapping import (
    validate_mapping,
)


class TestFarmBudgetAccountMapping(UnitTestCase):
    def setUp(self):
        self.mapping = frappe._dict(
            name="MAP-1", farm_budget="BUD-1", company="C1", farmer="F1", farm="Farm-1",
            budget_type="Expense", budget_category="Seeds", account="ACC-1", docstatus=1,
        )
        self.budget = frappe._dict(company="C1", farmer="F1", farm="Farm-1", status="Active")
        self.account = frappe._dict(company="C1", root_type="Expense", is_group=0)

    def test_submitted_mapping_locks_account_and_rejects_duplicate(self):
        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", side_effect=[self.budget, self.account]),
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(frappe.db, "sql", side_effect=[[("ACC-1",)], []]) as sql,
        ):
            validate_mapping(self.mapping)
        self.assertIn("FOR UPDATE", sql.call_args_list[0].args[0])
        self.assertIn("FOR UPDATE", sql.call_args_list[1].args[0])
        self.assertEqual(sql.call_args_list[1].args[1]["budget"], "BUD-1")

        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", side_effect=[self.budget, self.account]),
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(frappe.db, "sql", side_effect=[[("ACC-1",)], [("MAP-2",)]]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_mapping(self.mapping)

    def test_budget_ownership_and_company_must_match(self):
        self.budget.farm = "Farm-2"
        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", return_value=self.budget),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_mapping(self.mapping)

    def test_account_must_be_a_leaf_of_the_expected_company_and_type(self):
        for account in (
            frappe._dict(company="C2", root_type="Expense", is_group=0),
            frappe._dict(company="C1", root_type="Income", is_group=0),
            frappe._dict(company="C1", root_type="Expense", is_group=1),
        ):
            with (
                self.subTest(account=account),
                patch.object(frappe, "has_permission", return_value=True),
                patch.object(frappe.db, "get_value", side_effect=[self.budget, account]),
                self.assertRaises(frappe.ValidationError),
            ):
                validate_mapping(self.mapping)

    def test_unlisted_budget_category_and_inaccessible_records_are_rejected(self):
        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", side_effect=[self.budget, self.account]),
            patch.object(frappe.db, "exists", return_value=False),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_mapping(self.mapping)
        with (
            patch.object(frappe, "has_permission", return_value=False),
            self.assertRaises(frappe.PermissionError),
        ):
            validate_mapping(self.mapping)

    def test_draft_budget_cannot_have_a_submitted_mapping(self):
        self.budget.status = "Draft"
        with (
            patch.object(frappe, "has_permission", return_value=True),
            patch.object(frappe.db, "get_value", side_effect=[self.budget, self.account]),
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(frappe.db, "sql") as sql,
            self.assertRaises(frappe.ValidationError),
        ):
            validate_mapping(self.mapping)
        sql.assert_not_called()
