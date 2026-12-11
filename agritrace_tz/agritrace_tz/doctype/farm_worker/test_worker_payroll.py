from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.worker_payroll import (
    set_fixed_worker_salary_slip_period,
    validate_employee_payroll_route,
    validate_farm_worker_employee_link,
    validate_fixed_worker_invoice_route,
    validate_task_settlement_route,
)


class TestWorkerPayrollRoutes(UnitTestCase):
    def test_per_task_worker_cannot_be_linked_to_employee(self):
        worker = frappe._dict(
            payment_type="Per Task",
            custom_employee="HR-EMP-00001",
        )

        with self.assertRaises(frappe.ValidationError):
            validate_farm_worker_employee_link(worker)

    def test_per_task_worker_cannot_receive_salary_assignment_or_slip(self):
        doc = frappe._dict(employee="HR-EMP-00001")
        worker = frappe._dict(name="Worker 1", payment_type="Per Task")

        with (
            patch.object(frappe.db, "get_value", return_value=worker),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_employee_payroll_route(doc)

    def test_salary_slip_cannot_duplicate_a_monthly_supplier_invoice(self):
        doc = frappe._dict(
            doctype="Salary Slip",
            employee="HR-EMP-00002",
            start_date="2026-12-01",
            end_date="2026-12-31",
        )
        worker = frappe._dict(name="Worker 2", payment_type="Monthly")

        with (
            patch.object(frappe.db, "get_value", side_effect=[worker, "PINV-001"]),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_employee_payroll_route(doc)

    def test_fixed_wage_assignment_rejects_attendance_prorated_earnings(self):
        doc = frappe._dict(
            doctype="Salary Structure Assignment",
            employee="HR-EMP-00003",
            salary_structure="WEEKLY-STRUCTURE",
        )
        worker = frappe._dict(name="Worker 1", payment_type="Weekly")
        structure = frappe._dict(
            payroll_frequency="Weekly",
            earnings=[
                frappe._dict(
                    salary_component="Basic",
                    depends_on_payment_days=1,
                )
            ],
        )

        with (
            patch.object(frappe.db, "get_value", return_value=worker),
            patch.object(frappe, "get_doc", return_value=structure),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_employee_payroll_route(doc)

    def test_weekly_salary_slip_period_defaults_to_monday_through_sunday(self):
        doc = frappe._dict(
            employee="HR-EMP-00003",
            payroll_frequency="Weekly",
            posting_date="2026-12-11",
            start_date=None,
            end_date=None,
        )
        worker = frappe._dict(name="Worker 1", payment_type="Weekly")

        with patch.object(frappe.db, "get_value", return_value=worker):
            set_fixed_worker_salary_slip_period(doc)

        self.assertEqual(str(doc.start_date), "2026-12-07")
        self.assertEqual(str(doc.end_date), "2026-12-13")

    def test_weekly_salary_slip_rejects_non_monday_start(self):
        doc = frappe._dict(
            employee="HR-EMP-00003",
            payroll_frequency="Weekly",
            posting_date="2026-12-11",
            start_date="2026-12-08",
            end_date="2026-12-14",
        )
        worker = frappe._dict(name="Worker 1", payment_type="Weekly")

        with (
            patch.object(frappe.db, "get_value", return_value=worker),
            self.assertRaises(frappe.ValidationError),
        ):
            set_fixed_worker_salary_slip_period(doc)

    def test_monthly_salary_slip_rejects_partial_calendar_month(self):
        doc = frappe._dict(
            employee="HR-EMP-00008",
            payroll_frequency="Monthly",
            posting_date="2026-11-30",
            start_date="2026-11-01",
            end_date="2026-11-29",
        )
        worker = frappe._dict(name="Worker 2", payment_type="Monthly")

        with (
            patch.object(frappe.db, "get_value", return_value=worker),
            self.assertRaises(frappe.ValidationError),
        ):
            set_fixed_worker_salary_slip_period(doc)

    def test_payroll_linked_worker_cannot_use_legacy_salary_invoice(self):
        worker = frappe._dict(
            name="Worker 1",
            custom_employee="HR-EMP-00001",
        )

        with self.assertRaises(frappe.ValidationError):
            validate_fixed_worker_invoice_route(worker)

    def test_fixed_wage_worker_cannot_use_task_settlement(self):
        assignment = frappe._dict(worker="Worker 1")

        with (
            patch.object(frappe.db, "get_value", return_value="Weekly"),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_task_settlement_route(assignment)

    def test_per_task_worker_can_use_task_settlement(self):
        assignment = frappe._dict(worker="Worker 1")

        with patch.object(frappe.db, "get_value", return_value="Per Task"):
            validate_task_settlement_route(assignment)
