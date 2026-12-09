# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today, flt


class IrrigationRecords(Document):
    def validate(self):
        self.validate_irrigation_date()
        self.validate_plot()
        self.validate_crop_cycle()
        self.validate_water_quantity()
        self.validate_duration()

    def validate_irrigation_date(self):
        if self.irrigation_date and getdate(self.irrigation_date) > getdate(today()):
            frappe.throw(_("Irrigation Date cannot be in the future."))

    def validate_plot(self):
        if not self.plot or not self.farm:
            return

        plot_farm = frappe.db.get_value(
            "Farm Plot",
            self.plot,
            "farm"
        )

        if plot_farm != self.farm:
            frappe.throw(
                _("The selected Plot does not belong to the selected Farm.")
            )

    def validate_crop_cycle(self):
        if not self.crop_cycle:
            return

        cycle = frappe.db.get_value(
            "Crop Cycle",
            self.crop_cycle,
            ["farmer", "farm", "farm_plot", "status"],
            as_dict=True
        )

        if not cycle:
            frappe.throw(_("The selected Crop Cycle does not exist."))

        if cycle.farmer != self.farmer:
            frappe.throw(_("The Crop Cycle belongs to another Farmer."))

        if cycle.farm != self.farm:
            frappe.throw(_("The Crop Cycle belongs to another Farm."))

        if self.plot and cycle.farm_plot != self.plot:
            frappe.throw(_("The Crop Cycle belongs to another Plot."))

        if cycle.status == "Cancelled":
            frappe.throw(_("A cancelled Crop Cycle cannot be used."))

    def validate_water_quantity(self):
        if flt(self.water_quantity) < 0:
            frappe.throw(_("Water Quantity cannot be negative."))

    def validate_duration(self):
        if flt(self.duration) < 0:
            frappe.throw(_("Irrigation Duration cannot be negative."))
