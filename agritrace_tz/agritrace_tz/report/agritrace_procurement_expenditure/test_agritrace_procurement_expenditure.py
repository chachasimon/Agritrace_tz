import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz.report.agritrace_procurement_expenditure.agritrace_procurement_expenditure import (
    build_rows,
)


class TestProcurementExpenditure(UnitTestCase):
    def test_partial_receipts_bills_and_payments_are_separate(self):
        common = dict(supplier="S1", custom_farmer="F1", custom_farm="Farm 1", status="To Receive")
        documents = {
            "Purchase Order": {"PO-1": frappe._dict(name="PO-1", transaction_date="2026-01-01", **common)},
            "Purchase Receipt": {"PR-1": frappe._dict(name="PR-1", posting_date="2026-01-02", **common)},
            "Purchase Invoice": {"PI-1": frappe._dict(name="PI-1", posting_date="2026-01-03", **common)},
        }
        item = dict(item_code="I1", item_group="G1", uom="Kg")
        items = {
            "Purchase Order": [frappe._dict(parent="PO-1", qty=10, **item)],
            "Purchase Receipt": [frappe._dict(parent="PR-1", purchase_order="PO-1", qty=6, **item)],
            "Purchase Invoice": [
                frappe._dict(parent="PI-1", purchase_order="PO-1", purchase_receipt="PR-1", qty=4, base_net_amount=40, **item),
                frappe._dict(parent="PI-1", purchase_order="PO-1", purchase_receipt="PR-1", qty=2, base_net_amount=20, **item),
            ],
        }
        balances = [{"invoice": "PI-1", "invoiced": 60, "paid": 20, "credit_note": 0, "outstanding": 40}]
        rows = build_rows(documents, items, balances, "TZS")
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(row.get("ordered_qty", 0) for row in rows), 10)
        self.assertEqual(sum(row.get("received_qty", 0) for row in rows), 6)
        self.assertEqual(sum(row.get("billed_qty", 0) for row in rows), 6)
        self.assertEqual(sum(row.get("paid") or 0 for row in rows), 20)
        self.assertEqual(sum(row.get("outstanding") or 0 for row in rows), 40)
        self.assertEqual(rows[1]["purchase_order"], "PO-1")

    def test_unavailable_balance_and_foreign_reference_are_not_invented(self):
        common = dict(supplier="S1", custom_farmer="F1", custom_farm="Farm 1", status="Submitted")
        documents = {
            "Purchase Order": {"PO-2": frappe._dict(name="PO-2", custom_farmer="F2", custom_farm="Farm 2")},
            "Purchase Receipt": {},
            "Purchase Invoice": {"PI-1": frappe._dict(name="PI-1", posting_date="2026-01-03", **common)},
        }
        items = {"Purchase Invoice": [frappe._dict(parent="PI-1", purchase_order="PO-2", purchase_receipt=None,
                                                    item_code="I1", item_group="G1", uom="Kg", qty=2, base_net_amount=20)]}
        rows = build_rows(documents, items, [], "TZS")
        self.assertNotIn("purchase_order", rows[0])
        self.assertIsNone(rows[1]["outstanding"])
