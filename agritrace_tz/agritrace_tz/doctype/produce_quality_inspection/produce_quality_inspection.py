# Copyright (c) 2026, aakvatech limited and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class ProducequalityInspection(Document):

    def validate(self):
        self.validate_harvest_record()
        self.validate_inspection_values()
        self.validate_quality_inspection()

    def validate_harvest_record(self):
        """Ensure the selected harvest belongs to the selected farmer."""

        if not self.harvest_record:
            frappe.throw(_("Please select a Harvest Record."))

        harvest = frappe.get_doc(
            "Harvest Record",
            self.harvest_record
        )

        if harvest.farmer != self.farmer:
            frappe.throw(
                _("The selected Harvest Record does not belong to this Farmer.")
            )

    def validate_inspection_values(self):
        """Validate agricultural inspection quantities and classification."""

        if flt(self.quantity_inspected) <= 0:
            frappe.throw(
                _("Quantity Inspected must be greater than zero.")
            )

        allowed_grades = [
            "Grade A",
            "Grade B",
            "Grade C",
            "Rejected"
        ]

        if self.grade not in allowed_grades:
            frappe.throw(_("Please select a valid produce grade."))

    def validate_quality_inspection(self):
        """Validate the linked ERPNext Quality Inspection."""

        if not self.quality_inspection:
            return

        quality_inspection = frappe.get_doc(
            "Quality Inspection",
            self.quality_inspection
        )

        if quality_inspection.docstatus == 2:
            frappe.throw(
                _("The linked Quality Inspection is cancelled.")
            )

        harvest = frappe.get_doc(
            "Harvest Record",
            self.harvest_record
        )

        # Validate the crop associated with the Harvest Record.
        if harvest.crop_cycle:
            crop_cycle = frappe.get_doc(
                "Crop Cycle",
                harvest.crop_cycle
            )

            if crop_cycle.crop:
                crop = frappe.get_doc(
                    "Crop",
                    crop_cycle.crop
                )

                expected_item = crop.custom_item

                if (
                    expected_item
                    and quality_inspection.item_code != expected_item
                ):
                    frappe.throw(
                        _("The linked Quality Inspection Item does not match the Harvest Record crop.")
                    )

        # Validate the Stock Entry reference.
        if (
            harvest.stock_entry
            and quality_inspection.reference_type == "Stock Entry"
            and quality_inspection.reference_name != harvest.stock_entry
        ):
            frappe.throw(
                _("The Quality Inspection references a different Stock Entry.")
            )

        # Synchronize agricultural quality status.
        if quality_inspection.status == "Accepted":
            self.qualitry_status = "Accepted"

        elif quality_inspection.status == "Rejected":
            self.qualitry_status = "Rejected"

        else:
            self.qualitry_status = "Requires Review"

        # Copy the ERPNext inspector where available.
        if quality_inspection.inspected_by:
            self.inspector = quality_inspection.inspected_by