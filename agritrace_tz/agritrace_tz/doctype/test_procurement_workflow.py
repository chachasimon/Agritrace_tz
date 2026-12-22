from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.purchase_order import validate_purchase_order
from agritrace_tz.agritrace_tz.purchase_receipt import validate_purchase_receipt
from agritrace_tz.agritrace_tz.purchase_invoice import (
    validate_monthly_worker_salary_invoice,
    validate_purchase_invoice,
)
from agritrace_tz.agritrace_tz.payment_entry import (
    validate_farmer_payment_entry,
    validate_farmer_supplier_payment,
)
from agritrace_tz.agritrace_tz.farm_worker_payment import validate_worker_payment_journal_entry
from agritrace_tz.agritrace_tz.permission import get_payment_entry_query


class TestProcurementWorkflow(UnitTestCase):
    def test_legacy_task_invoice_cannot_be_settled_by_payment_entry(self):
        doc = frappe._dict(references=[
            frappe._dict(reference_doctype="Purchase Invoice", reference_name="PINV-1")
        ])
        with patch.object(frappe.db, "get_value", return_value="ASSIGNMENT-1"), self.assertRaisesRegex(
            frappe.ValidationError, "settlement is disabled"
        ):
            validate_farmer_payment_entry(doc)

    def test_legacy_task_invoice_cannot_be_settled_by_journal_entry(self):
        doc = frappe._dict(accounts=[
            frappe._dict(reference_type="Purchase Invoice", reference_name="PINV-1")
        ])
        with patch.object(frappe.db, "get_value", return_value="ASSIGNMENT-1"), self.assertRaisesRegex(
            frappe.ValidationError, "settlement is disabled"
        ):
            validate_worker_payment_journal_entry(doc)

    def test_ordinary_journal_entry_remains_allowed(self):
        doc = frappe._dict(accounts=[
            frappe._dict(reference_type="Purchase Invoice", reference_name="PINV-1")
        ])
        with patch.object(frappe.db, "get_value", return_value=None):
            validate_worker_payment_journal_entry(doc)

    def test_new_fixed_wage_worker_invoice_is_rejected(self):
        doc = frappe._dict(
            custom_farm_worker="Worker-1",
            custom_salary_month="2026-12-01",
            custom_farm_worker_assignment=None,
            is_new=lambda: True,
        )

        with self.assertRaises(frappe.ValidationError):
            validate_monthly_worker_salary_invoice(doc)

    def test_existing_fixed_wage_invoice_cannot_be_submitted(self):
        doc = frappe._dict(
            custom_farm_worker="Worker-1",
            custom_salary_month="2026-12-01",
            custom_farm_worker_assignment=None,
            is_new=lambda: False,
        )

        with self.assertRaises(frappe.ValidationError):
            validate_monthly_worker_salary_invoice(doc, "before_submit")

    def test_ordinary_procurement_invoice_is_not_treated_as_worker_payroll(self):
        doc = frappe._dict(
            custom_farm_worker=None,
            custom_salary_month=None,
            custom_farm_worker_assignment=None,
        )

        validate_monthly_worker_salary_invoice(doc)

    def test_legacy_task_invoice_still_uses_task_settlement_validation(self):
        doc = frappe._dict(
            custom_farm_worker="Worker-1",
            custom_salary_month=None,
            custom_farm_worker_assignment="ASSIGNMENT-1",
        )

        with patch(
            "agritrace_tz.agritrace_tz.purchase_invoice.validate_task_purchase_invoice"
        ) as validate_task_invoice:
            validate_monthly_worker_salary_invoice(doc)

        validate_task_invoice.assert_called_once_with(doc)

    def test_farmer_payment_entry_permissions_keep_only_legacy_task_route(self):
        with (
            patch.object(frappe, "get_roles", return_value=["Farmer"]),
            patch(
                "agritrace_tz.agritrace_tz.permission.get_linked_farmer",
                return_value="Farmer-1",
            ),
        ):
            condition = get_payment_entry_query("farmer@example.com")

        self.assertIn("custom_farm_worker_assignment", condition)
        self.assertNotIn("COALESCE(pi.custom_salary_month, '') !=", condition)

    def test_purchase_order_accepts_partial_material_request_fulfillment(self):
        doc = frappe._dict(
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            set_warehouse=None,
            items=[
                frappe._dict(
                    item_code="Seed",
                    warehouse=None,
                    qty=60,
                    material_request="MR-1",
                    material_request_item="MR-ITEM-1",
                )
            ],
        )

        mr_item = frappe._dict(
            qty=100,
            ordered_qty=40,
            item_code="Seed",
        )
        with (
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=[
                    "Farmer-1",
                    frappe._dict(
                        material_request_type="Purchase",
                        custom_farmer="Farmer-1",
                        custom_farm="Farm-1",
                    ),
                    mr_item,
                ],
            ),
        ):
            validate_purchase_order(doc)

    def test_purchase_order_rejects_quantity_above_material_request_balance(self):
        doc = frappe._dict(
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            set_warehouse=None,
            items=[
                frappe._dict(
                    item_code="Seed",
                    warehouse=None,
                    qty=61,
                    material_request="MR-1",
                    material_request_item="MR-ITEM-1",
                )
            ],
        )

        mr_item = frappe._dict(
            qty=100,
            ordered_qty=40,
            item_code="Seed",
        )
        with (
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=[
                    "Farmer-1",
                    frappe._dict(
                        material_request_type="Purchase",
                        custom_farmer="Farmer-1",
                        custom_farm="Farm-1",
                    ),
                    mr_item,
                ],
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_purchase_order(doc)

    def test_purchase_receipt_accepts_partial_receipt(self):
        doc = frappe._dict(
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            set_warehouse=None,
            items=[
                frappe._dict(
                    item_code="Seed",
                    warehouse=None,
                    qty=30,
                    purchase_order="PO-1",
                    purchase_order_item="PO-ITEM-1",
                )
            ],
        )
        po_item = frappe._dict(
            qty=100,
            received_qty=70,
            item_code="Seed",
            parent="PO-1",
        )
        with (
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=[
                    "Farmer-1",
                    frappe._dict(
                        custom_farmer="Farmer-1",
                        custom_farm="Farm-1",
                    ),
                    po_item,
                    po_item,
                ],
            ),
        ):
            validate_purchase_receipt(doc)

    def test_purchase_receipt_rejects_quantity_above_po_balance(self):
        doc = frappe._dict(
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            set_warehouse=None,
            items=[
                frappe._dict(
                    item_code="Seed",
                    warehouse=None,
                    qty=31,
                    purchase_order="PO-1",
                    purchase_order_item="PO-ITEM-1",
                )
            ],
        )
        po_item = frappe._dict(
            qty=100,
            received_qty=70,
            item_code="Seed",
            parent="PO-1",
        )
        with (
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=[
                    "Farmer-1",
                    frappe._dict(
                        custom_farmer="Farmer-1",
                        custom_farm="Farm-1",
                    ),
                    po_item,
                    po_item,
                ],
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_purchase_receipt(doc)

    def test_supplier_payment_accepts_partial_invoice_payment(self):
        doc = frappe._dict(
            payment_type="Pay",
            party_type="Supplier",
            party="Supplier-1",
            custom_farmer=None,
            custom_farm=None,
            references=[
                frappe._dict(
                    reference_doctype="Purchase Invoice",
                    reference_name="PINV-1",
                    allocated_amount=200,
                )
            ],
        )
        invoice = frappe._dict(
            name="PINV-1",
            docstatus=1,
            supplier="Supplier-1",
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            custom_farm_worker=None,
            custom_salary_month=None,
            custom_farm_worker_assignment=None,
            outstanding_amount=500,
        )
        with patch.object(
            frappe.db,
            "get_value",
            side_effect=["Farmer-1", invoice, "Farmer-1"],
        ):
            validate_farmer_supplier_payment(doc)

        self.assertEqual(doc.custom_farmer, "Farmer-1")
        self.assertEqual(doc.custom_farm, "Farm-1")

    def test_supplier_payment_rejects_allocation_above_outstanding(self):
        doc = frappe._dict(
            payment_type="Pay",
            party_type="Supplier",
            party="Supplier-1",
            custom_farmer=None,
            custom_farm=None,
            references=[
                frappe._dict(
                    reference_doctype="Purchase Invoice",
                    reference_name="PINV-1",
                    allocated_amount=501,
                )
            ],
        )
        invoice = frappe._dict(
            name="PINV-1",
            docstatus=1,
            supplier="Supplier-1",
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            custom_farm_worker=None,
            custom_salary_month=None,
            custom_farm_worker_assignment=None,
            outstanding_amount=500,
        )
        with (
            patch.object(
                frappe.db,
                "get_value",
                side_effect=["Farmer-1", invoice, "Farmer-1"],
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_farmer_supplier_payment(doc)

    def test_purchase_invoice_rejects_linked_document_from_another_farmer(self):
        doc = frappe._dict(
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            custom_farm_worker=None,
            custom_farm_worker_assignment=None,
            custom_salary_month=None,
            items=[
                frappe._dict(
                    item_code="Seed",
                    qty=10,
                    purchase_order="PO-1",
                    purchase_receipt=None,
                    po_detail=None,
                    pr_detail=None,
                )
            ],
        )
        with (
            patch.object(frappe, "get_roles", return_value=[]),
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=[
                    "Farmer-1",
                    frappe._dict(
                        custom_farmer="Farmer-2",
                        custom_farm="Farm-1",
                    ),
                ],
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_purchase_invoice(doc)

    def test_procurement_payment_rejects_farm_worker_invoice(self):
        doc = frappe._dict(
            payment_type="Pay",
            party_type="Supplier",
            party="Supplier-1",
            custom_farmer=None,
            custom_farm=None,
            references=[
                frappe._dict(
                    reference_doctype="Purchase Invoice",
                    reference_name="PINV-WORKER",
                    allocated_amount=100,
                )
            ],
        )
        invoice = frappe._dict(
            name="PINV-WORKER",
            docstatus=1,
            supplier="Supplier-1",
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            custom_farm_worker="Worker-1",
            custom_salary_month="2026-12-01",
            custom_farm_worker_assignment=None,
            outstanding_amount=100,
        )
        with (
            patch.object(
                frappe.db,
                "get_value",
                side_effect=["Farmer-1", invoice],
            ),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_farmer_supplier_payment(doc)

    def test_purchase_invoice_accepts_partial_billing_against_purchase_order(self):
        doc = frappe._dict(
            name="PINV-NEW",
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            custom_farm_worker=None,
            custom_farm_worker_assignment=None,
            custom_salary_month=None,
            items=[
                frappe._dict(
                    item_code="Seed",
                    qty=40,
                    purchase_order="PO-1",
                    purchase_receipt=None,
                    po_detail="PO-ITEM-1",
                    pr_detail=None,
                )
            ],
        )
        po_item = frappe._dict(
            parent="PO-1",
            item_code="Seed",
            qty=100,
            received_qty=100,
        )
        with (
            patch.object(frappe, "get_roles", return_value=[]),
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=[
                    "Farmer-1",
                    frappe._dict(
                        custom_farmer="Farmer-1",
                        custom_farm="Farm-1",
                    ),
                    po_item,
                ],
            ),
            patch.object(frappe.db, "sql", return_value=[(60,)]),
        ):
            validate_purchase_invoice(doc)

    def test_purchase_invoice_rejects_billing_above_outstanding_order_quantity(self):
        doc = frappe._dict(
            name="PINV-NEW",
            custom_farmer="Farmer-1",
            custom_farm="Farm-1",
            custom_farm_worker=None,
            custom_farm_worker_assignment=None,
            custom_salary_month=None,
            items=[
                frappe._dict(
                    item_code="Seed",
                    qty=41,
                    purchase_order="PO-1",
                    purchase_receipt=None,
                    po_detail="PO-ITEM-1",
                    pr_detail=None,
                )
            ],
        )
        po_item = frappe._dict(
            parent="PO-1",
            item_code="Seed",
            qty=100,
            received_qty=100,
        )
        with (
            patch.object(frappe, "get_roles", return_value=[]),
            patch.object(frappe.db, "exists", return_value=True),
            patch.object(
                frappe.db,
                "get_value",
                side_effect=[
                    "Farmer-1",
                    frappe._dict(
                        custom_farmer="Farmer-1",
                        custom_farm="Farm-1",
                    ),
                    po_item,
                ],
            ),
            patch.object(frappe.db, "sql", return_value=[(60,)]),
            self.assertRaises(frappe.ValidationError),
        ):
            validate_purchase_invoice(doc)
