import json
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from agritrace_tz.agritrace_tz import reporting_cards


class TestReportingCards(UnitTestCase):
    def test_workspace_blocks_reference_workspace_labels(self):
        path = Path(__file__).parent / "workspace/agritrace_reports/agritrace_reports.json"
        workspace = json.loads(path.read_text())
        labels = {
            "chart": {row["label"] for row in workspace["charts"]},
            "number_card": {row["label"] for row in workspace["number_cards"]},
        }
        for block in json.loads(workspace["content"]):
            if block["type"] in labels:
                self.assertIn(block["data"][f"{block['type']}_name"], labels[block["type"]])

    def test_counts_use_card_filters_and_permission_scoped_rows(self):
        records = {
            "Farmer": [
                {"name": "F1", "farmer": "F1"},
                {"name": "F2", "farmer": "F2"},
            ],
            "Farm": [
                {"name": "Farm1", "farmer": "F1", "status": "Active"},
                {"name": "Farm2", "farmer": "F1", "status": "Inactive"},
                {"name": "Farm3", "farmer": "F2", "status": "Active"},
            ],
            "Crop Cycle": [
                {"farm": "Farm1", "farmer": "F1", "status": "Planted"},
                {"farm": "Farm1", "farmer": "F1", "status": "Growing"},
                {"farm": "Farm2", "farmer": "F1", "status": "Completed"},
                {"farm": "Farm3", "farmer": "F2", "status": "Harvesting"},
                {"farm": "Farm3", "farmer": "F2", "status": "Planned"},
            ],
        }

        def scoped_count(doctype, fields, filters, **kwargs):
            visible = records[doctype]
            if frappe.session.user == "F1":
                visible = [row for row in visible if row["farmer"] == frappe.session.user]
            for field, value in filters.items():
                if isinstance(value, list) and value[0] == "in":
                    visible = [row for row in visible if row[field] in value[1]]
                else:
                    visible = [row for row in visible if row[field] == value]
            if fields == ["farmer"]:
                return [frappe._dict(row) for row in visible]
            return [frappe._dict(result=len(visible))]

        cards = [
            "agritrace_registered_farmers",
            "agritrace_active_farms",
            "agritrace_active_crop_cycles",
        ]
        base = Path(__file__).parent / "number_card"
        with patch.object(frappe, "get_list", side_effect=scoped_count), patch.object(
            frappe, "has_permission", return_value=True
        ), patch.object(
            frappe, "get_roles", side_effect=lambda user: ["AgriTrace Manager"] if user == "manager" else []
        ), patch.object(frappe, "get_all", return_value=["Farm1"]):
            for user, expected in (("Administrator", [2, 2, 3]), ("F1", [1, 1, 2]), ("manager", [1, 1, 2])):
                with patch.dict(frappe.session, {"user": user}):
                    actual = []
                    for name in cards:
                        card = frappe._dict(json.loads((base / name / f"{name}.json").read_text()))
                        self.assertEqual(card.type, "Custom")
                        actual.append(getattr(reporting_cards, card.method.rsplit(".", 1)[1])()["value"])
                    self.assertEqual(actual, expected)

    def test_harvest_never_adds_incompatible_units(self):
        rows = [
            [None, None, None, None, None, None, 10, "Kg"],
            [None, None, None, None, None, None, 2, "Kg"],
            [None, None, None, None, None, None, 3, "Nos"],
        ]
        with patch.object(frappe, "has_permission", return_value=True), patch.object(
            reporting_cards.agritrace_crop_production_report, "get_data", return_value=rows
        ):
            self.assertEqual(reporting_cards.harvested_production(), "Unavailable: mixed UOMs")
            self.assertEqual(reporting_cards.harvested_production({"uom": "Kg"}), "12 Kg")
            rows[0][7] = None
            self.assertEqual(reporting_cards.harvested_production(), "Unavailable: missing UOM")

    def test_sales_revenue_uses_owned_invoices_and_income_ledger_entries(self):
        calls = []

        def get_list(doctype, **kwargs):
            calls.append((doctype, kwargs))
            return {
                "Sales Invoice": [
                    frappe._dict(name="S1", custom_farmer="F1", custom_farm="Farm1"),
                    frappe._dict(name="S2", custom_farmer="F2", custom_farm="Farm1"),
                ],
                "Farm": [frappe._dict(name="Farm1", farmer="F1")],
                "Account": ["Income"],
                "GL Entry": [frappe._dict(name="G1", credit=120, debit=20)],
            }[doctype]

        filters = frappe._dict(company="C", from_date="2026-01-01", to_date="2026-12-31")
        with patch.object(reporting_cards, "financial_filters", return_value=filters), patch.object(
            reporting_cards.agritrace_farm_ledger_allocation, "validate_filters"
        ), patch.object(frappe, "has_permission", return_value=True), patch.object(
            frappe, "get_list", side_effect=get_list
        ):
            self.assertEqual(reporting_cards.sales_revenue(), {"value": 100})
        ledger_filters = calls[-1][1]["filters"]
        self.assertEqual(ledger_filters["voucher_no"], ["in", ["S1"]])
        self.assertEqual(ledger_filters["is_cancelled"], 0)

    def test_expenses_and_balances_disclose_unavailable_attribution(self):
        filters = frappe._dict(company="C")
        with patch.object(reporting_cards, "financial_filters", return_value=filters), patch.object(
            reporting_cards.agritrace_farm_ledger_allocation, "execute",
            return_value=([], [{"farm": None, "expense": 100}], None),
        ), patch.object(
            reporting_cards.farm_party_balances, "execute",
            return_value=([], [{"outstanding": 50}, {"outstanding": None}], None),
        ):
            self.assertEqual(reporting_cards.mapped_expenses(), "Not allocated")
            self.assertEqual(reporting_cards.receivables(), "Accounting balance unavailable")

    def test_dashboard_defaults_and_date_validation(self):
        with patch.object(reporting_cards, "today", return_value="2026-06-15"):
            filters = reporting_cards.get_filters(None)
            self.assertEqual(str(filters.from_date), "2026-01-01")
            self.assertEqual(filters.to_date, "2026-06-15")
            self.assertEqual(reporting_cards.get_filters("").to_date, "2026-06-15")
            self.assertFalse(reporting_cards.get_filters(None, False).get("from_date"))
            with self.assertRaises(frappe.ValidationError):
                reporting_cards.get_filters({"from_date": "2026-07-01"})
