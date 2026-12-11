from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.doctype.farm_worker_payroll_adjustment.farm_worker_payroll_adjustment import (
    FarmWorkerPayrollAdjustment,
)


class TestFarmWorkerPayrollAdjustment(UnitTestCase):
    def test_weekly_period_must_be_monday_through_sunday(self):
        adjustment = frappe.get_doc(
            {
                "doctype": "Farm Worker Payroll Adjustment",
                "payment_type": "Weekly",
                "period_start": "2026-12-07",
                "period_end": "2026-12-13",
            }
        )

        adjustment.validate_period()

        adjustment.period_start = "2026-12-08"
        with self.assertRaises(frappe.ValidationError):
            adjustment.validate_period()

    def test_monthly_period_must_cover_calendar_month(self):
        adjustment = frappe.get_doc(
            {
                "doctype": "Farm Worker Payroll Adjustment",
                "payment_type": "Monthly",
                "period_start": "2026-11-01",
                "period_end": "2026-11-30",
            }
        )

        adjustment.validate_period()

        adjustment.period_end = "2026-11-29"
        with self.assertRaises(frappe.ValidationError):
            adjustment.validate_period()

    def test_non_deduction_salary_component_is_rejected(self):
        adjustment = frappe.get_doc(
            {
                "doctype": "Farm Worker Payroll Adjustment",
                "salary_component": "Basic",
                "amount": 1000,
                "reason": "Approved unpaid absence",
            }
        )
        component = frappe._dict(
            type="Earning",
            disabled=0,
            is_income_tax_component=0,
            variable_based_on_taxable_salary=0,
            statistical_component=0,
            do_not_include_in_total=0,
        )

        with (
            patch.object(frappe.db, "get_value", return_value=component),
            self.assertRaises(frappe.ValidationError),
        ):
            adjustment.validate_adjustment()

    def test_missing_company_account_is_rejected(self):
        adjustment = frappe.get_doc(
            {
                "doctype": "Farm Worker Payroll Adjustment",
                "company": "Company",
                "salary_component": "Farm Wage Adjustment",
                "amount": 1000,
                "reason": "Approved unpaid absence",
            }
        )
        component = frappe._dict(
            type="Deduction",
            disabled=0,
            is_income_tax_component=0,
            variable_based_on_taxable_salary=0,
            statistical_component=0,
            do_not_include_in_total=0,
        )

        with (
            patch.object(frappe.db, "get_value", side_effect=[component, None]),
            self.assertRaises(frappe.ValidationError),
        ):
            adjustment.validate_adjustment()

    def test_approval_creates_linked_additional_salary_deduction(self):
        adjustment = frappe.get_doc(
            {
                "doctype": "Farm Worker Payroll Adjustment",
                "name": "FWA-2026-00001",
                "employee": "EMP-1",
                "company": "Company",
                "salary_component": "Farm Wage Adjustment",
                "amount": 25000,
                "period_start": "2026-12-07",
                "period_end": "2026-12-13",
            }
        )
        additional_salary = MagicMock(name="AdditionalSalary")
        additional_salary.name = "HR-ADS-2026-12-00001"

        with (
            patch.object(frappe.db, "get_value", return_value=None),
            patch(
                "agritrace_tz.agritrace_tz.doctype.farm_worker_payroll_adjustment.farm_worker_payroll_adjustment.frappe.get_doc",
                return_value=additional_salary,
            ) as get_doc,
            patch.object(adjustment, "db_set") as db_set,
        ):
            adjustment.on_submit()

        additional_salary.insert.assert_called_once_with()
        additional_salary.submit.assert_called_once_with()
        doc_args = get_doc.call_args.args[0]
        self.assertEqual(doc_args["doctype"], "Additional Salary")
        self.assertEqual(doc_args["employee"], "EMP-1")
        self.assertEqual(doc_args["salary_component"], "Farm Wage Adjustment")
        self.assertEqual(doc_args["amount"], 25000)
        self.assertEqual(doc_args["payroll_date"], "2026-12-13")
        self.assertEqual(doc_args["overwrite_salary_structure_amount"], 0)
        self.assertEqual(doc_args["ref_doctype"], "Farm Worker Payroll Adjustment")
        self.assertEqual(doc_args["ref_docname"], "FWA-2026-00001")
        db_set.assert_called_once_with(
            "additional_salary",
            "HR-ADS-2026-12-00001",
            update_modified=False,
        )

    def test_cancelling_adjustment_cancels_linked_additional_salary(self):
        adjustment = frappe.get_doc(
            {
                "doctype": "Farm Worker Payroll Adjustment",
                "additional_salary": "HR-ADS-2026-12-00001",
            }
        )
        additional_salary = MagicMock()
        additional_salary.docstatus = 1

        with patch(
            "agritrace_tz.agritrace_tz.doctype.farm_worker_payroll_adjustment.farm_worker_payroll_adjustment.frappe.get_doc",
            return_value=additional_salary,
        ):
            adjustment.on_cancel()

        self.assertTrue(additional_salary.flags.ignore_permissions)
        additional_salary.cancel.assert_called_once_with()

    def test_only_approved_roles_can_submit_adjustment(self):
        adjustment = frappe.get_doc(
            {
                "doctype": "Farm Worker Payroll Adjustment",
                "employee": "EMP-1",
                "period_start": "2026-12-07",
                "period_end": "2026-12-13",
            }
        )

        with (
            patch("frappe.get_roles", return_value=["HR User"]),
            patch.object(adjustment, "validate_salary_slip_not_created"),
            patch.object(adjustment, "validate_unique_period_adjustment"),
            self.assertRaises(frappe.ValidationError),
        ):
            adjustment.before_submit()
