import frappe
from frappe.utils import flt, getdate
from frappe.model.document import Document


class AgriculturalActivity(Document):

    def validate(self):
        self.validate_farmer()
        self.validate_farm()
        self.validate_plot()
        self.validate_crop_cycle()
        self.validate_activity_type()
        self.validate_activity_inputs()
        self.validate_activity_workers()
        self.calculate_activity_costs()

    def validate_farmer(self):
        farmer_status = frappe.db.get_value(
            "Farmer",
            self.farmer,
            "status"
        )

        if farmer_status is None:
            frappe.throw("The selected Farmer does not exist.")

        if farmer_status != "Active":
            frappe.throw("The selected Farmer is not active.")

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
        plot = frappe.db.get_value(
            "Farm Plot",
            self.farm_plot,
            ["farm", "status"],
            as_dict=True
        )

        if not plot:
            frappe.throw("The selected Farm Plot does not exist.")

        if plot.farm != self.farm:
            frappe.throw(
                "The selected Farm Plot does not belong to this Farm."
            )

        if plot.status != "Active":
            frappe.throw("The selected Farm Plot is not active.")

    def validate_crop_cycle(self):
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

        if cycle.plot != self.farm_plot:
            frappe.throw(
                "The Crop Cycle does not belong to this Farm Plot."
            )

        if cycle.status == "Cancelled":
            frappe.throw(
                "You cannot record an activity under a cancelled Crop Cycle."
            )

    def validate_activity_type(self):
        is_active = frappe.db.get_value(
            "Farm Activity Type",
            self.activity_type,
            "is_active"
        )

        if is_active is None:
            frappe.throw(
                "The selected Farm Activity Type does not exist."
            )

        if not is_active:
            frappe.throw(
                "The selected Farm Activity Type is inactive."
            )

    def validate_activity_inputs(self):
        for row in self.activity_input:

            if not row.custom_item:
                frappe.throw(
                    f"Please select an Item for input {row.input_name}."
                )

            if not row.custom_source_warehouse:
                frappe.throw(
                    f"Please select a Source Warehouse for input {row.input_name}."
                )

            if not row.unit:
                frappe.throw(
                    f"Please select a Unit for input {row.input_name}."
                )

            if flt(row.quantity) <= 0:
                frappe.throw(
                    f"Quantity must be greater than zero for input "
                    f"{row.input_name}."
                )

            if flt(row.unit_cost) < 0:
                frappe.throw(
                    f"Unit Cost cannot be negative for input "
                    f"{row.input_name}."
                )

            # Validate Item
            item = frappe.db.get_value(
                "Item",
                row.custom_item,
                ["stock_uom", "is_stock_item"],
                as_dict=True
            )

            if not item:
                frappe.throw(
                    f"Item {row.custom_item} does not exist."
                )

            if not item.is_stock_item:
                frappe.throw(
                    f"Item {row.custom_item} is not a Stock Item."
                )

            # Validate UOM conversion
            if row.unit == item.stock_uom:
                conversion_factor = 1
            else:
                conversion_factor = frappe.db.get_value(
                    "UOM Conversion Detail",
                    {
                        "parent": row.custom_item,
                        "parenttype": "Item",
                        "parentfield": "uoms",
                        "uom": row.unit
                    },
                    "conversion_factor"
                )

            if not conversion_factor or flt(conversion_factor) <= 0:
                frappe.throw(
                    f"No valid UOM conversion exists for "
                    f"{row.custom_item} from {row.unit} "
                    f"to {item.stock_uom}. Please configure it in Item."
                )

            # Validate Source Warehouse
            warehouse = frappe.db.get_value(
                "Warehouse",
                row.custom_source_warehouse,
                [
                    "company",
                    "is_group",
                    "custom_farmer",
                    "custom_farm",
                    "custom_is_agritrace_warehouse"
                ],
                as_dict=True
            )

            if not warehouse:
                frappe.throw(
                    f"Warehouse {row.custom_source_warehouse} does not exist."
                )

            if not warehouse.custom_is_agritrace_warehouse:
                frappe.throw(
                    f"Warehouse {row.custom_source_warehouse} "
                    "is not an AgriTrace Warehouse."
                )

            if warehouse.custom_farmer != self.farmer:
                frappe.throw(
                    f"Warehouse {row.custom_source_warehouse} "
                    "does not belong to this Farmer."
                )

            if warehouse.custom_farm != self.farm:
                frappe.throw(
                    f"Warehouse {row.custom_source_warehouse} "
                    "does not belong to this Farm."
                )

            if warehouse.is_group:
                frappe.throw(
                    f"Warehouse {row.custom_source_warehouse} "
                    "is a group warehouse. Select a leaf warehouse."
                )

            company = frappe.defaults.get_user_default("Company")

            if not company:
                company = frappe.db.get_single_value(
                    "Global Defaults",
                    "default_company"
                )

            if warehouse.company != company:
                frappe.throw(
                    f"Warehouse {row.custom_source_warehouse} "
                    "does not belong to the default Company."
                )

    def validate_activity_workers(self):
        area_unit = frappe.db.get_value(
            "Farm Plot",
            self.farm_plot,
            "area_unit"
        )

        for row in self.activity_worker:

            if not row.worker_name:
                frappe.throw("Please select a Farm Worker.")

            worker = frappe.db.get_value(
                "Farm Worker",
                row.worker_name,
                ["farmer", "status", "payment_type", "default_wage"],
                as_dict=True
            )

            if not worker:
                frappe.throw(
                    f"Farm Worker {row.worker_name} does not exist."
                )

            if not worker.farmer:
                frappe.throw(
                    f"Worker {row.worker_name} does not have "
                    "a registered Farmer."
                )

            if worker.farmer != self.farmer:
                frappe.throw(
                    f"Worker {row.worker_name} does not belong "
                    f"to Farmer {self.farmer}."
                )

            if worker.status != "Active":
                frappe.throw(
                    f"Worker {row.worker_name} is not active."
                )

            if not self.activity_date:
                frappe.throw(
                    "Activity Date is required when assigning workers."
                )

            # Find assignments for this worker and activity
            assignments = frappe.get_all(
                "Farm Worker Assignment",
                filters={
                    "farmer": self.farmer,
                    "worker": row.worker_name,
                    "farm": self.farm,
                    "status": "Active",
                    "start_date": ["<=", self.activity_date]
                },
                fields=[
                    "name",
                    "plot",
                    "crop_cycle",
                    "start_date",
                    "end_date"
                ]
            )

            valid_assignment = False

            for assignment in assignments:

                if (
                    assignment.end_date
                    and getdate(assignment.end_date) < getdate(self.activity_date)
                ):
                    continue

                if assignment.plot and assignment.plot != self.farm_plot:
                    continue

                if (
                    assignment.crop_cycle
                    and assignment.crop_cycle != self.crop_cycle
                ):
                    continue

                valid_assignment = True
                break

            if not valid_assignment:
                frappe.throw(
                    f"Worker {row.worker_name} does not have an active "
                    f"assignment matching this Agricultural Activity "
                    f"on {self.activity_date}."
                )

            if flt(row.hours_worked) <= 0:
                frappe.throw(
                    f"Hours Worked must be greater than zero for worker "
                    f"{row.worker_name}."
                )

            # Calculate wages according to Payment Type
            if worker.payment_type == "Daily":

                # Daily wages are only earned for completed activities
                if self.select_lplq != "Completed":
                    row.wages = 0

                else:
                    if flt(worker.default_wage) <= 0:
                        frappe.throw(
                            f"Please configure a valid Default Wage "
                            f"for worker {row.worker_name}."
                        )

                    # Find other completed activities on the same date
                    activity_filters = {
                        "activity_date": self.activity_date,
                        "select_lplq": "Completed"
                    }

                    if self.name:
                        activity_filters["name"] = ["!=", self.name]

                    completed_activities = frappe.get_all(
                        "Agricultural Activity",
                        filters=activity_filters,
                        pluck="name"
                    )

                    already_paid_for_day = False

                    if completed_activities:
                        already_paid_for_day = frappe.db.exists(
                            "Activity Worker",
                            {
                                "parent": ["in", completed_activities],
                                "parenttype": "Agricultural Activity",
                                "parentfield": "activity_worker",
                                "worker_name": row.worker_name
                            }
                        )

                    if already_paid_for_day:
                        row.wages = 0
                    else:
                        row.wages = flt(worker.default_wage)

            elif worker.payment_type == "Per Task":

                if flt(row.custom_quantity_worked) <= 0:
                    frappe.throw(
                        f"Quantity Worked must be greater than zero "
                        f"for worker {row.worker_name}."
                    )

                if not area_unit:
                    frappe.throw(
                        "Please configure the Area Unit on the Farm Plot."
                    )

                if flt(worker.default_wage) <= 0:
                    frappe.throw(
                        f"Please configure a valid Default Wage "
                        f"for worker {row.worker_name}."
                    )

                row.wages = (
                    flt(row.custom_quantity_worked)
                    * flt(worker.default_wage)
                )

            elif worker.payment_type in ("Weekly", "Monthly"):
                row.wages = 0

            if flt(row.wages) < 0:
                frappe.throw(
                    f"Wages cannot be negative for worker "
                    f"{row.worker_name}."
                )    

    def calculate_activity_costs(self):
        total_input_cost = 0
        total_labour_cost = 0

        for row in self.activity_input:
            row.total_cost = flt(row.quantity) * flt(row.unit_cost)
            total_input_cost += row.total_cost

        for row in self.activity_worker:
            total_labour_cost += flt(row.wages)

        self.total_input_cost = total_input_cost
        self.total_labour_cost = total_labour_cost

        self.total_activity_cost = (
            total_input_cost + total_labour_cost
        )


    def on_submit(self):
        """Create a Draft Material Issue Stock Entry on submission."""
        # Like Harvest Record, create the linked Stock Entry automatically.
        # Activities without input consumption do not need a Stock Entry.
        if self.activity_input:
            self._create_stock_entry()

    @frappe.whitelist()
    def create_stock_entry(self):
        """Keep the existing manual button available for Draft Activities."""

        if self.is_new():
            frappe.throw(
                "Please save the Agricultural Activity before creating Stock Entry."
            )

        self.check_permission("write")
        self.reload()

        if self.docstatus != 0:
            frappe.throw(
                "Stock Entry can only be created from a Draft Agricultural Activity."
            )

        if not self.activity_input:
            frappe.throw(
                "Please add at least one Activity Input before creating Stock Entry."
            )

        # Re-run the existing document validations before manual creation.
        self.validate()
        return self._create_stock_entry()

    def _create_stock_entry(self):
        """Create and link a Draft ERPNext Material Issue Stock Entry."""

        # Prevent duplicate Stock Entries.
        if self.custom_stock_entry:
            frappe.throw(
                f"Stock Entry {self.custom_stock_entry} "
                "has already been created for this Agricultural Activity."
            )

        # Get the default Company.
        company = frappe.defaults.get_user_default("Company")

        if not company:
            company = frappe.db.get_single_value(
                "Global Defaults",
                "default_company"
            )

        if not company:
            frappe.throw(
                "Please configure a default Company before creating Stock Entry."
            )

        # Create ERPNext Stock Entry as Material Issue.
        stock_entry = frappe.new_doc("Stock Entry")
        stock_entry.stock_entry_type = "Material Issue"
        stock_entry.company = company
        stock_entry.custom_farmer = self.farmer
        stock_entry.custom_farm = self.farm
        stock_entry.custom_farm_plot = self.farm_plot
        stock_entry.custom_agricultural_activity = self.name
        stock_entry.posting_date = frappe.utils.today()

        # Transfer each Activity Input into a Stock Entry item row.
        for row in self.activity_input:
            item = frappe.db.get_value(
                "Item",
                row.custom_item,
                ["stock_uom", "is_stock_item"],
                as_dict=True
            )

            if not item or not item.is_stock_item:
                frappe.throw(
                    f"{row.custom_item} is not a valid Stock Item."
                )

            # Determine the UOM conversion factor.
            if row.unit == item.stock_uom:
                conversion_factor = 1
            else:
                conversion_factor = frappe.db.get_value(
                    "UOM Conversion Detail",
                    {
                        "parent": row.custom_item,
                        "parenttype": "Item",
                        "parentfield": "uoms",
                        "uom": row.unit
                    },
                    "conversion_factor"
                )

            if not conversion_factor or flt(conversion_factor) <= 0:
                frappe.throw(
                    f"Invalid UOM conversion for Item {row.custom_item}."
                )

            stock_entry.append(
                "items",
                {
                    "item_code": row.custom_item,
                    "qty": flt(row.quantity),
                    "uom": row.unit,
                    "stock_uom": item.stock_uom,
                    "conversion_factor": flt(conversion_factor),
                    "s_warehouse": row.custom_source_warehouse
                }
            )

        # Insert as Draft; user submits the Stock Entry separately.
        stock_entry.insert()

        # Link the newly created Stock Entry back to this Activity.
        self.db_set("custom_stock_entry", stock_entry.name)

        return {
            "stock_entry": stock_entry.name,
            "status": "Draft",
            "items_count": len(stock_entry.items)
        }