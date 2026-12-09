# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today, flt


class FarmEquipmentusage(Document):

    def validate(self):
        self.validate_farmer()
        self.validate_farm()
        self.validate_asset()
        self.validate_plot()
        self.validate_crop_cycle()
        self.validate_usage_date()
        self.validate_readings()
        self.validate_fuel_cost()
        self.validate_operator()

    def validate_farmer(self):
        if not self.farmer:
            frappe.throw(_("Please select a Farmer."))

        farmer_status = frappe.db.get_value(
            "Farmer",
            self.farmer,
            "status"
        )

        if farmer_status != "Active":
            frappe.throw(_("Only active Farmers can record equipment usage."))

    def validate_farm(self):
        if not self.farm:
            frappe.throw(_("Please select a Farm."))

        farm = frappe.db.get_value(
            "Farm",
            self.farm,
            ["farmer", "status"],
            as_dict=True
        )

        if not farm:
            frappe.throw(_("The selected Farm does not exist."))

        if farm.farmer != self.farmer:
            frappe.throw(
                _("The selected Farm does not belong to this Farmer.")
            )

        if farm.status != "Active":
            frappe.throw(_("Equipment usage cannot be recorded for an inactive Farm."))

    def validate_asset(self):
        if not self.phone_number:
            frappe.throw(_("Please select an Asset."))

        asset = frappe.db.get_value(
            "Asset",
            self.phone_number,
            [
                "custom_is_agritrace_equipment",
                "custom_farmer",
                "custom_farm",
                "status"
            ],
            as_dict=True
        )

        if not asset:
            frappe.throw(_("The selected Asset does not exist."))

        if not asset.custom_is_agritrace_equipment:
            frappe.throw(
                _("The selected Asset is not registered as AgriTrace Equipment.")
            )

        if asset.custom_farmer != self.farmer:
            frappe.throw(
                _("The selected Asset does not belong to this Farmer.")
            )

        if asset.custom_farm != self.farm:
            frappe.throw(
                _("The selected Asset is not assigned to this Farm.")
            )

        if asset.status in ["Sold", "Scrapped", "Cancelled", "Out of Order", "In Maintenance"]:
            frappe.throw(
                _("This Asset is not currently available for usage.")
            )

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
            frappe.throw(_("The selected Farm Plot does not exist."))

        if plot.farm != self.farm:
            frappe.throw(
                _("The selected Plot does not belong to this Farm.")
            )

        if plot.status != "Active":
            frappe.throw(
                _("Equipment usage cannot be recorded for an inactive Plot.")
            )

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
            frappe.throw(_("The selected Crop Cycle does not exist."))

        if cycle.farmer != self.farmer:
            frappe.throw(_("The Crop Cycle belongs to another Farmer."))

        if cycle.farm != self.farm:
            frappe.throw(_("The Crop Cycle belongs to another Farm."))

        if cycle.plot and cycle.plot != self.plot:
            frappe.throw(_("The Crop Cycle belongs to another Plot."))

        if cycle.status == "Cancelled":
            frappe.throw(_("A cancelled Crop Cycle cannot be used."))

    def validate_usage_date(self):
        if self.usage_date and getdate(self.usage_date) > getdate(today()):
            frappe.throw(_("Usage Date cannot be in the future."))

    def validate_readings(self):
        has_start = self.start_reading is not None and self.start_reading != ""
        has_end = self.end_reading is not None and self.end_reading != ""

        if has_start != has_end:
            frappe.throw(
                _("Please provide both Start Reading and End Reading.")
            )

        if has_start and has_end:
            start = flt(self.start_reading)
            end = flt(self.end_reading)

            if start < 0 or end < 0:
                frappe.throw(_("Equipment readings cannot be negative."))

            if end < start:
                frappe.throw(
                    _("End Reading cannot be less than Start Reading.")
                )

            self.usage_duration = end - start

        elif self.usage_duration is not None:
            if flt(self.usage_duration) < 0:
                frappe.throw(_("Usage Duration cannot be negative."))

    def validate_fuel_cost(self):
        if flt(self.fuel_cost) < 0:
            frappe.throw(_("Fuel Cost cannot be negative."))

    def validate_operator(self):
        if not self.operator:
            return

        worker = frappe.db.get_value(
            "Farm Worker",
            self.operator,
            ["farmer", "status"],
            as_dict=True
        )

        if not worker:
            frappe.throw(_("The selected Operator does not exist."))

        if worker.farmer != self.farmer:
            frappe.throw(
                _("The selected Operator does not belong to this Farmer.")
            )

        if worker.status != "Active":
            frappe.throw(_("Only active workers can operate equipment."))
