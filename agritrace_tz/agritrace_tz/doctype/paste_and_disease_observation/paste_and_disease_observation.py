# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today


class PasteAndDiseaseObservation(Document):
    def validate(self):
        self.set_default_status()
        self.validate_required_fields()
        self.validate_observation_date()
        self.validate_farm()
        self.validate_plot()
        self.validate_crop_cycle()

    def set_default_status(self):
        if not self.status:
            self.status = "Open"

    def validate_required_fields(self):
        if not self.farmer:
            frappe.throw(_("Please select a Farmer."))

        if not self.farm:
            frappe.throw(_("Please select a Farm."))

    def validate_observation_date(self):
        if (
            self.observation_date
            and getdate(self.observation_date) > getdate(today())
        ):
            frappe.throw(_("Observation Date cannot be in the future."))

    def validate_farm(self):
        farm_farmer = frappe.db.get_value(
            "Farm",
            self.farm,
            "farmer"
        )

        if not farm_farmer:
            frappe.throw(_("The selected Farm does not exist or has no Farmer."))

        if farm_farmer != self.farmer:
            frappe.throw(
                _("The selected Farm does not belong to the selected Farmer.")
            )

    def validate_plot(self):
        if not self.plot:
            return

        plot_farm = frappe.db.get_value(
            "Farm Plot",
            self.plot,
            "farm"
        )

        if not plot_farm:
            frappe.throw(_("The selected Farm Plot does not exist."))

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
