import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from agritrace_tz.agritrace_tz.worker_payroll import (
    PER_TASK_RETIREMENT_DATE,
    is_legacy_per_task_work_date,
)


class FarmWorkerAssignment(Document):

    def validate(self):
        self.set_default_status()
        self.validate_required_fields()
        self.validate_farmer()
        self.validate_worker()
        self.validate_farm()
        self.validate_plot()
        self.validate_crop_cycle()
        self.validate_dates()
        self.validate_tasks()

    def set_default_status(self):
        if not self.status:
            self.status = "Active"

    def validate_required_fields(self):
        required_fields = {
            "farmer": "Farmer",
            "worker": "Worker",
            "farm": "Farm",
            "start_date": "Start Date"
        }

        for field, label in required_fields.items():
            if not self.get(field):
                frappe.throw(f"{label} is required.")

    def validate_farmer(self):
        status = frappe.db.get_value(
            "Farmer",
            self.farmer,
            "status"
        )

        if status is None:
            frappe.throw("The selected Farmer does not exist.")

        if status != "Active":
            frappe.throw("The selected Farmer is not active.")

    def validate_worker(self):
        worker = frappe.db.get_value(
            "Farm Worker",
            self.worker,
            ["farmer", "status"],
            as_dict=True
        )

        if not worker:
            frappe.throw("The selected Farm Worker does not exist.")

        if worker.farmer != self.farmer:
            frappe.throw(
                "The selected Worker does not belong to this Farmer."
            )

        if worker.status != "Active":
            frappe.throw("The selected Worker is not active.")

    def validate_farm(self):
        farm = frappe.db.get_value(
            "Farm",
            self.farm,
            ["farmer", "status"],
            as_dict=True
        )

        if not farm:
            frappe.throw("The selected Farm does not exist.")

        if farm.farmer != self.farmer:
            frappe.throw(
                "The selected Farm does not belong to this Farmer."
            )

        if farm.status != "Active":
            frappe.throw("The selected Farm is not active.")

    def validate_plot(self):
        if not self.plot:
            return

        plot = frappe.db.get_value(
            "Farm Plot",
            self.plot,
            ["farm", "status"],
            as_dict=True
        )

        if not plot:
            frappe.throw("The selected Farm Plot does not exist.")

        if plot.farm != self.farm:
            frappe.throw(
                "The selected Plot does not belong to this Farm."
            )

        if plot.status != "Active":
            frappe.throw("The selected Farm Plot is not active.")

    def validate_crop_cycle(self):
        if not self.crop_cycle:
            return

        cycle = frappe.db.get_value(
            "Crop Cycle",
            self.crop_cycle,
            ["farmer", "farm", "plot", "status"],
            as_dict=True
        )

        if not cycle:
            frappe.throw("The selected Crop Cycle does not exist.")

        if cycle.farmer != self.farmer:
            frappe.throw(
                "The Crop Cycle does not belong to this Farmer."
            )

        if cycle.farm != self.farm:
            frappe.throw(
                "The Crop Cycle does not belong to this Farm."
            )

        if self.plot and cycle.plot != self.plot:
            frappe.throw(
                "The Crop Cycle does not belong to this Farm Plot."
            )

        if cycle.status == "Cancelled":
            frappe.throw(
                "You cannot assign a worker to a cancelled Crop Cycle."
            )

    def validate_dates(self):
        if self.end_date and getdate(self.end_date) < getdate(self.start_date):
            frappe.throw(
                "End Date cannot be earlier than Start Date."
            )

        if self.status not in ["Active", "Completed", "Cancelled"]:
            frappe.throw("Invalid Assignment Status.")

    def validate_tasks(self):
        tasks = self.get("custom_farm_worker_task") or []
        previous = self.get_doc_before_save()
        worker_payment_type = frappe.db.get_value(
            "Farm Worker", self.worker, "payment_type"
        )
        previous_tasks = {
            task.name: task
            for task in (previous.get("custom_farm_worker_task") or [])
        } if previous else {}
        current_task_names = {task.name for task in tasks}

        if worker_payment_type == "Per Task":
            if not previous:
                frappe.throw(
                    "Per Task is retired for new Assignments. Use a Daily, Weekly, or Monthly worker."
                )

            new_tasks = [
                task for task in tasks
                if not task.name or task.name not in previous_tasks
            ]
            if new_tasks:
                frappe.throw(
                    "New Per Task work is retired. Farm workers are paid through HRMS Payroll."
                )

            protected_task_fields = (
                "activity_type",
                "work_date",
                "quantity_worked",
                "rate_per_task",
                "wages",
                "completion_status",
            )
            for task in tasks:
                old_task = previous_tasks.get(task.name)
                if (
                    old_task
                    and not is_legacy_per_task_work_date(old_task.work_date)
                    and any(
                        task.get(field) != old_task.get(field)
                        for field in protected_task_fields
                    )
                ):
                    frappe.throw(
                        "Per Task work dated {0} is not eligible for new work or settlement. Only work before {1} is retained as legacy."
                        .format(
                            old_task.work_date or _("undated"),
                            PER_TASK_RETIREMENT_DATE,
                        )
                    )

        has_approved_previous_task = any(
            task.farmer_approved for task in previous_tasks.values()
        )

        if previous and has_approved_previous_task:
            protected_assignment_fields = (
                "worker",
                "farmer",
                "farm",
                "start_date",
                "end_date",
            )
            if any(
                self.get(field) != previous.get(field)
                for field in protected_assignment_fields
            ):
                frappe.throw(
                    "Assignment ownership, worker, and dates cannot change after daily work is approved."
                )

        if any(
            task.farmer_approved and task.name not in current_task_names
            for task in previous_tasks.values()
        ):
            frappe.throw("Farmer-approved daily work cannot be deleted.")

        for task in tasks:
            # Run the existing Farm Worker Task validation.
            task.run_method("validate")
            previous_task = previous_tasks.get(task.name)

            if task.farmer_approved:
                if not (
                    task.farmer_approved_by
                    and task.farmer_approved_on
                    and task.attendance
                ):
                    frappe.throw(
                        "Farmer approval must include the approver, approval date, "
                        "and linked Attendance."
                    )

                if not previous_task or not previous_task.farmer_approved:
                    if (
                        frappe.flags.approving_daily_work_assignment != self.name
                        or not previous_task
                    ):
                        frappe.throw(
                            "Daily work can only be approved using the Farmer approval action."
                        )
                else:
                    protected_fields = (
                        "activity_type",
                        "work_date",
                        "quantity_worked",
                        "rate_per_task",
                        "wages",
                        "completion_status",
                        "amount_paid",
                        "payment_status",
                        "farmer_approved_by",
                        "farmer_approved_on",
                        "attendance",
                    )
                    if any(
                        task.get(field) != previous_task.get(field)
                        for field in protected_fields
                    ):
                        frappe.throw(
                            "Approved daily work and its approval details cannot be changed."
                        )
            elif any(
                task.get(field)
                for field in ("farmer_approved_by", "farmer_approved_on", "attendance")
            ):
                frappe.throw(
                    "Approval details cannot be set unless the Farmer approval action is used."
                )
            elif previous_task and previous_task.farmer_approved:
                frappe.throw("Farmer-approved daily work cannot be unapproved.")

            # Every task must have a work date.
            if not task.work_date:
                frappe.throw(
                    f"Work Date is required for task {task.activity_type}."
                )

            work_date = getdate(task.work_date)
            start_date = getdate(self.start_date)

            if not self.end_date:
                frappe.throw(
                    "End Date is required when worker tasks are added."
                )

            end_date = getdate(self.end_date)

            if work_date < start_date or work_date > end_date:
                frappe.throw(
                    f"Work Date for {task.activity_type} must be "
                    f"between {start_date} and {end_date}."
                )