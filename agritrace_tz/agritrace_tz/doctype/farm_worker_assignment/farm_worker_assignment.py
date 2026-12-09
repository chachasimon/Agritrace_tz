import frappe
from frappe.model.document import Document
from frappe.utils import getdate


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

        for task in tasks:
            # Run the existing Farm Worker Task validation.
            task.run_method("validate")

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