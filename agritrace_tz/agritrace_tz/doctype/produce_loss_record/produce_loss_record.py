# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, today


class Producelossrecord(Document):

    def validate(self):
        self.validate_farmer_and_farm()
        self.validate_crop_cycle()
        self.validate_harvest_record()
        self.validate_loss_date()
        self.validate_quantity()
        self.validate_estimated_value()

    def validate_farmer_and_farm(self):
        if not self.farmer or not self.farm:
            frappe.throw(_("Please select both Farmer and Farm."))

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
            frappe.throw(
                _("Loss records cannot be created for an inactive Farm.")
            )

    def validate_crop_cycle(self):
        if not self.crop_cycle:
            return

        cycle = frappe.db.get_value(
            "Crop Cycle",
            self.crop_cycle,
            ["farmer", "farm", "status"],
            as_dict=True
        )

        if not cycle:
            frappe.throw(_("The selected Crop Cycle does not exist."))

        if cycle.farmer != self.farmer:
            frappe.throw(_("The Crop Cycle belongs to another Farmer."))

        if cycle.farm != self.farm:
            frappe.throw(_("The Crop Cycle belongs to another Farm."))

        if cycle.status == "Cancelled":
            frappe.throw(
                _("A cancelled Crop Cycle cannot be used.")
            )

    def validate_harvest_record(self):
        if not self.harvest_record:
            return

        harvest = frappe.db.get_value(
            "Harvest Record",
            self.harvest_record,
            ["farmer", "farm", "crop_cycle"],
            as_dict=True
        )

        if not harvest:
            frappe.throw(_("The selected Harvest Record does not exist."))

        if harvest.farmer != self.farmer:
            frappe.throw(
                _("The Harvest Record belongs to another Farmer.")
            )

        if harvest.farm != self.farm:
            frappe.throw(
                _("The Harvest Record belongs to another Farm.")
            )

        if self.crop_cycle and harvest.crop_cycle != self.crop_cycle:
            frappe.throw(
                _("The Harvest Record belongs to another Crop Cycle.")
            )

    def validate_loss_date(self):
        if self.loss_date and getdate(self.loss_date) > getdate(today()):
            frappe.throw(_("Loss Date cannot be in the future."))

    def validate_quantity(self):
        if self.quantity_lost is None or self.quantity_lost == "":
            return

        if flt(self.quantity_lost) <= 0:
            frappe.throw(_("Quantity Lost must be greater than zero."))

        if not self.uom:
            frappe.throw(
                _("Please select a UOM when entering Quantity Lost.")
            )

    def validate_estimated_value(self):
        if flt(self.estimated_value) < 0:
            frappe.throw(_("Estimated Value cannot be negative."))
