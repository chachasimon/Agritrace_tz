import calendar

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, now_datetime


APPROVER_ROLES = {"AgriTrace Manager", "HR Manager", "System Manager"}
ADJUSTMENT_COMPONENT = "Farm Wage Adjustment"


class FarmWorkerPayrollAdjustment(Document):
    def validate(self):
        self.set_worker_details()
        self.validate_period()
        self.validate_adjustment()
        self.validate_salary_slip_not_created()
        self.validate_unique_period_adjustment()

    def set_worker_details(self):
        worker = frappe.db.get_value(
            "Farm Worker",
            self.worker,
            [
                "worker_name",
                "payment_type",
                "custom_employee",
                "farmer",
                "custom_farm",
            ],
            as_dict=True,
        )
        if not worker:
            frappe.throw(_("Select a valid Farm Worker."))
        if worker.payment_type not in {"Weekly", "Monthly"}:
            frappe.throw(
                _("Payroll adjustments are only for fixed Weekly or Monthly workers.")
            )
        if not worker.custom_employee:
            frappe.throw(
                _("Link this fixed-wage Farm Worker to an HRMS Employee first.")
            )

        company = frappe.db.get_value("Employee", worker.custom_employee, "company")
        if not company:
            frappe.throw(
                _("The linked HRMS Employee must have a Company before payroll adjustment.")
            )

        self.employee = worker.custom_employee
        self.payment_type = worker.payment_type
        self.farmer = worker.farmer
        self.farm = worker.custom_farm
        self.company = company
        self.currency = frappe.db.get_value("Company", company, "default_currency")

    def validate_period(self):
        if not self.period_start or not self.period_end:
            frappe.throw(_("Enter both payroll period dates."))

        start = getdate(self.period_start)
        end = getdate(self.period_end)
        if end < start:
            frappe.throw(_("Period End cannot be earlier than Period Start."))

        if self.payment_type == "Weekly":
            if start.isoweekday() != 1 or end.isoweekday() != 7:
                frappe.throw(
                    _("Weekly payroll periods must run Monday through Sunday.")
                )
            if (end - start).days != 6:
                frappe.throw(_("A weekly payroll period must be exactly seven days."))
        elif self.payment_type == "Monthly":
            last_day = calendar.monthrange(start.year, start.month)[1]
            if start.day != 1 or end != start.replace(day=last_day):
                frappe.throw(
                    _("Monthly payroll periods must cover one complete calendar month.")
                )

    def validate_adjustment(self):
        if flt(self.amount) <= 0:
            frappe.throw(_("Adjustment Amount must be greater than zero."))

        if not self.reason or not self.reason.strip():
            frappe.throw(_("Explain the reason for this payroll adjustment."))

        if self.salary_component != ADJUSTMENT_COMPONENT:
            frappe.throw(
                _("Use the dedicated Farm Wage Adjustment Salary Component.")
            )

        component = frappe.db.get_value(
            "Salary Component",
            self.salary_component,
            [
                "type",
                "disabled",
                "is_income_tax_component",
                "variable_based_on_taxable_salary",
                "statistical_component",
                "do_not_include_in_total",
            ],
            as_dict=True,
        )
        if (
            not component
            or component.type != "Deduction"
            or component.disabled
            or component.is_income_tax_component
            or component.variable_based_on_taxable_salary
            or component.statistical_component
            or component.do_not_include_in_total
        ):
            frappe.throw(
                _(
                    "Choose an enabled, non-tax Deduction Salary Component that affects net pay."
                )
            )

        account = frappe.db.get_value(
            "Salary Component Account",
            {"parent": self.salary_component, "company": self.company},
            "account",
        )
        if not account:
            frappe.throw(
                _(
                    "Configure a company-specific account for the Farm Wage Adjustment Salary Component before approving adjustments."
                )
            )
        account_details = frappe.db.get_value(
            "Account",
            account,
            ["company", "is_group", "disabled"],
            as_dict=True,
        )
        if (
            not account_details
            or account_details.company != self.company
            or account_details.is_group
            or account_details.disabled
        ):
            frappe.throw(
                _("The Salary Component account must be an active, non-group account in the worker's Company.")
            )

    def validate_salary_slip_not_created(self):
        existing_slip = frappe.db.get_value(
            "Salary Slip",
            {
                "employee": self.employee,
                "docstatus": ["<", 2],
                "start_date": ["<=", self.period_end],
                "end_date": [">=", self.period_start],
            },
            "name",
        )
        if existing_slip:
            frappe.throw(
                _(
                    "Salary Slip {0} already exists for an overlapping period. Cancel or remove the draft slip before recording an adjustment."
                ).format(existing_slip)
            )

    def validate_unique_period_adjustment(self):
        existing = frappe.db.get_value(
            "Farm Worker Payroll Adjustment",
            {
                "employee": self.employee,
                "period_start": self.period_start,
                "period_end": self.period_end,
                "docstatus": 1,
                "name": ["!=", self.name or ""],
            },
            "name",
        )
        if existing:
            frappe.throw(
                _(
                    "Approved adjustment {0} already exists for this worker and payroll period. Update that record instead."
                ).format(existing)
            )

    def before_submit(self):
        if not APPROVER_ROLES.intersection(frappe.get_roles()):
            frappe.throw(
                _("Only an HR Manager, AgriTrace Manager, or System Manager can approve adjustments.")
            )
        self.validate_salary_slip_not_created()
        self.validate_unique_period_adjustment()
        self.approved_by = frappe.session.user
        self.approved_on = now_datetime()

    def on_submit(self):
        existing = frappe.db.get_value(
            "Additional Salary",
            {
                "ref_doctype": self.doctype,
                "ref_docname": self.name,
                "docstatus": ["!=", 2],
            },
            "name",
        )
        if existing:
            frappe.throw(
                _("An HRMS Additional Salary already exists for this adjustment: {0}.").format(
                    existing
                )
            )

        additional_salary = frappe.get_doc(
            {
                "doctype": "Additional Salary",
                "employee": self.employee,
                "company": self.company,
                "salary_component": self.salary_component,
                "amount": self.amount,
                "payroll_date": self.period_end,
                "is_recurring": 0,
                "overwrite_salary_structure_amount": 0,
                "ref_doctype": self.doctype,
                "ref_docname": self.name,
            }
        )
        additional_salary.flags.ignore_permissions = True
        additional_salary.insert()
        additional_salary.submit()
        self.db_set("additional_salary", additional_salary.name, update_modified=False)

    def before_cancel(self):
        self.validate_salary_slip_not_created()

    def on_cancel(self):
        if not self.additional_salary:
            return

        additional_salary = frappe.get_doc("Additional Salary", self.additional_salary)
        if additional_salary.docstatus == 1:
            additional_salary.flags.ignore_permissions = True
            additional_salary.cancel()
