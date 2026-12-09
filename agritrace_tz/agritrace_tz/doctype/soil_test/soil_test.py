# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today


class SoilTest(Document):
    def validate(self):
        self.validate_test_date()
        self.validate_plot()
        self.validate_soil_ph()

    def validate_test_date(self):
        if self.test_date and getdate(self.test_date) > getdate(today()):
            frappe.throw(_("Test Date cannot be in the future."))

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

    def validate_soil_ph(self):
        if self.soil_ph is None or self.soil_ph == "":
            return

        soil_ph = float(self.soil_ph)

        if not 0 <= soil_ph <= 14:
            frappe.throw(_("Soil pH must be between 0 and 14."))