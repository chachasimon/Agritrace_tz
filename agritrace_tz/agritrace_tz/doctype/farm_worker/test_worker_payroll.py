from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.doctype.farm_worker_assignment.farm_worker_assignment import (
    FarmWorkerAssignment,
)
from agritrace_tz.agritrace_tz.doctype.farm_worker.farm_worker import (
    generate_monthly_salary_invoice,
)
from agritrace_tz.agritrace_tz.worker_payroll import (
    PER_TASK_RETIREMENT_DATE,
    set_fixed_worker_salary_slip_period,
    validate_employee_payroll_route,
    validate_farm_worker_employee_link,
    validate_daily_worker_salary_slip,
    validate_fixed_worker_invoice_route,
    validate_fixed_salary_structure,
    validate_no_legacy_task_settlement,
    validate_no_overlapping_salary_slip,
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

    def test_fixed_wage_workers_must_be_linked_to_hrms_employee(self):
        for payment_type in ("Daily", "Weekly", "Monthly"):
            with self.subTest(payment_type=payment_type):
                worker = frappe._dict(
                    payment_type=payment_type,
                    custom_employee=None,
                )

                with self.assertRaises(frappe.ValidationError):
                    validate_farm_worker_employee_link(worker)

    def test_fixed_wage_worker_with_employee_link_passes_route_validation(self):
        for payment_type in ("Daily", "Weekly", "Monthly"):
            with self.subTest(payment_type=payment_type):
                worker = frappe._dict(
                    payment_type=payment_type,
                    custom_employee="HR-EMP-00001",
                )

                validate_farm_worker_employee_link(worker)

    def test_monthly_salary_invoice_endpoint_is_retired(self):
        with self.assertRaisesRegex(
            frappe.ValidationError,
            "must be paid through HRMS payroll",
        ):
            generate_monthly_salary_invoice("Worker 1", "2026-12-01")

    def test_new_per_task_worker_is_rejected(self):
        worker = frappe._dict(
            payment_type="Per Task",
            custom_employee=None,
            get_doc_before_save=lambda: None,
        )

        with self.assertRaises(frappe.ValidationError):
            validate_farm_worker_employee_link(worker)

    def test_existing_per_task_worker_can_still_be_edited_for_legacy_settlement(self):
        previous = frappe._dict(payment_type="Per Task")
        worker = frappe._dict(
            payment_type="Per Task",
            custom_employee=None,
            get_doc_before_save=lambda: previous,
        )

        validate_farm_worker_employee_link(worker)

    def test_all_payroll_frequencies_require_legacy_balance_reconciliation(self):
        previous = frappe._dict(payment_type="Per Task")
        for frequency in ("Daily", "Weekly", "Monthly"):
            worker = frappe._dict(
                name="Worker-1", payment_type=frequency, custom_employee="EMP-1",
                get_doc_before_save=lambda: previous,
            )
            with patch(
                "agritrace_tz.agritrace_tz.worker_payroll.validate_legacy_task_settlements"
            ) as validate:
                validate_farm_worker_employee_link(worker)
                validate.assert_called_once_with("Worker-1")

    def test_task_settlement_route_rejects_pre_retirement_assignment(self):
        assignment = frappe._dict(name="ASSIGNMENT-OLD", worker="Worker 1")
        with self.assertRaisesRegex(frappe.ValidationError, "settlement is disabled"):
            validate_task_settlement_route(assignment)

        self.assertEqual(str(PER_TASK_RETIREMENT_DATE), "2026-12-16")

    def test_task_settlement_route_rejects_new_assignment(self):
        assignment = frappe._dict(name="ASSIGNMENT-NEW", worker="Worker 1")
        with (
            patch.object(
                frappe.db,
                "get_value",
                side_effect=["Per Task", "2026-12-16 00:00:00"],
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_task_settlement_route(assignment)

    def test_new_assignment_for_existing_per_task_worker_is_rejected(self):
        assignment = FarmWorkerAssignment(
            {"doctype": "Farm Worker Assignment", "worker": "Worker 1"}
        )

        with (
            patch.object(frappe.db, "get_value", return_value="Per Task"),
            patch.object(assignment, "get_doc_before_save", return_value=None),
            self.assertRaises(frappe.ValidationError),
        ):
            assignment.validate_tasks()

    def test_post_retirement_task_rows_cannot_be_changed(self):
        previous_task = frappe._dict(
            name="TASK-1",
            activity_type="Harvesting",
            work_date="2026-12-16",
            quantity_worked=1,
            rate_per_task=100,
            wages=100,
            completion_status="Complete",
        )
        previous = frappe._dict(custom_farm_worker_task=[previous_task])
        assignment = FarmWorkerAssignment(
            {
                "doctype": "Farm Worker Assignment",
                "worker": "Worker 1",
                "custom_farm_worker_task": [
                    frappe._dict(
                        name="TASK-1",
                        activity_type="Planting",
                        work_date="2026-12-16",
                        quantity_worked=1,
                        rate_per_task=100,
                        wages=100,
                        completion_status="Complete",
                    )
                ],
            }
        )

        with (
            patch.object(frappe.db, "get_value", return_value="Per Task"),
            patch.object(assignment, "get_doc_before_save", return_value=previous),
            self.assertRaises(frappe.ValidationError),
        ):
            assignment.validate_tasks()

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
            patch.object(frappe.db, "sql", return_value=[]),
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

    def test_daily_salary_slip_period_is_one_date(self):
        doc = frappe._dict(
            employee="HR-EMP-00009",
            payroll_frequency="Daily",
            posting_date="2026-12-11",
            start_date=None,
            end_date=None,
        )
        worker = frappe._dict(name="Worker 3", payment_type="Daily")

        with patch.object(frappe.db, "get_value", return_value=worker):
            set_fixed_worker_salary_slip_period(doc)

        self.assertEqual(str(doc.start_date), "2026-12-11")
        self.assertEqual(str(doc.end_date), "2026-12-11")

    def test_daily_salary_slip_rejects_unapproved_work(self):
        doc = frappe._dict(
            employee="HR-EMP-00009",
            start_date="2026-12-11",
            end_date="2026-12-11",
            salary_structure=None,
            name="SAL-SLIP-NEW",
        )
        worker = frappe._dict(name="Worker 3", worker_name="Worker Three")

        with (
            patch.object(frappe.db, "sql", return_value=[]),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_daily_worker_salary_slip(doc, worker)

    def test_daily_salary_slip_accepts_approved_work_and_present_attendance(self):
        work_date = "2026-12-11"
        doc = frappe._dict(
            employee="HR-EMP-00009",
            start_date=work_date,
            end_date=work_date,
            salary_structure=None,
            name="SAL-SLIP-NEW",
        )
        worker = frappe._dict(name="Worker 3", worker_name="Worker Three")
        approved_task = frappe._dict(attendance="ATT-001")
        attendance = frappe._dict(
            status="Present",
            docstatus=1,
            employee=doc.employee,
            attendance_date=work_date,
        )

        with (
            patch.object(
                frappe.db,
                "sql",
                side_effect=[[approved_task], [], []],
            ),
            patch.object(frappe.db, "get_value", return_value=attendance),
        ):
            validate_daily_worker_salary_slip(doc, worker)

    def test_daily_salary_structure_uses_unprorated_daily_rate(self):
        worker = frappe._dict(name="Worker 3", payment_type="Daily")
        structure = frappe._dict(
            payroll_frequency="Daily",
            earnings=[
                frappe._dict(
                    salary_component="Basic",
                    depends_on_payment_days=0,
                )
            ],
        )

        with patch.object(frappe, "get_doc", return_value=structure):
            validate_fixed_salary_structure(worker, "DAILY-STRUCTURE")

    def test_daily_salary_structure_rejects_payment_day_proration(self):
        worker = frappe._dict(name="Worker 3", payment_type="Daily")
        structure = frappe._dict(
            payroll_frequency="Daily",
            earnings=[
                frappe._dict(
                    salary_component="Basic",
                    depends_on_payment_days=1,
                )
            ],
        )

        with (
            patch.object(frappe, "get_doc", return_value=structure),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_fixed_salary_structure(worker, "DAILY-STRUCTURE")

    def test_daily_payroll_rejects_legacy_task_invoice(self):
        with (
            patch.object(frappe.db, "sql", return_value=[frappe._dict(name="PINV-001")]),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_no_legacy_task_settlement("Worker 3", "2026-12-11")

    def test_daily_salary_slip_rejects_overlapping_period(self):
        doc = frappe._dict(
            employee="HR-EMP-00009",
            start_date="2026-12-11",
            end_date="2026-12-11",
            name="SAL-SLIP-NEW",
        )
        worker = frappe._dict(name="Worker 3", payment_type="Daily")

        with (
            patch.object(
                frappe.db,
                "sql",
                side_effect=[[], [frappe._dict(name="SAL-SLIP-001")]],
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_no_overlapping_salary_slip(doc, worker)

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

    def test_per_task_worker_cannot_use_task_settlement(self):
        assignment = frappe._dict(worker="Worker 1")

        with self.assertRaisesRegex(frappe.ValidationError, "settlement is disabled"):
            validate_task_settlement_route(assignment)
