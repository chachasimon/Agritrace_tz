import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from agritrace_tz.agritrace_tz.permission import get_linked_farmer, is_privileged_user


def _resolve_farmer_for_portal(user):
    """Resolve the logged-in Farmer without allowing cross-Farmer access."""
    if not user or user == "Guest":
        frappe.throw(_("Please log in to access your dashboard."), frappe.PermissionError)

    roles = frappe.get_roles(user)
    if not (is_privileged_user(user) or "Farmer" in roles):
        frappe.throw(_("You do not have access to the farmer portal."), frappe.PermissionError)

    farmer = get_linked_farmer(user)
    if not farmer:
        frappe.throw(
            _("Your user account is not linked to a Farmer record."),
            frappe.PermissionError,
        )

    return farmer


@frappe.whitelist()
def get_farmer_dashboard_summary():
    """Return a Farmer-scoped summary intended for the dashboard and portal pages."""
    farmer = _resolve_farmer_for_portal(frappe.session.user)
    today = getdate(nowdate())
    year_start = today.replace(month=1, day=1)

    farms = frappe.get_all(
        "Farm",
        filters={"farmer": farmer},
        fields=["name", "farm_name", "status"],
        order_by="creation desc",
        limit_page_length=5,
    )

    active_farm_count = frappe.db.count(
        "Farm",
        {"farmer": farmer, "status": "Active"},
    )
    crop_cycles = frappe.db.count("Crop Cycle", {"farmer": farmer})
    active_activities = frappe.db.count("Agricultural Activity", {"farmer": farmer})
    harvest_records = frappe.db.count("Harvest Record", {"farmer": farmer})

    expense_total = frappe.db.sql(
        """
            SELECT COALESCE(SUM(amount), 0)
            FROM `tabFarm Expense`
            WHERE farmer = %s AND expense_date BETWEEN %s AND %s
        """,
        (farmer, year_start, today),
    )[0][0] or 0

    income_total = frappe.db.sql(
        """
            SELECT COALESCE(SUM(amount), 0)
            FROM `tabFarm Income`
            WHERE farmer = %s AND income_date BETWEEN %s AND %s
        """,
        (farmer, year_start, today),
    )[0][0] or 0

    return {
        "farmer": farmer,
        "farmer_name": frappe.db.get_value("Farmer", farmer, "farmer_name"),
        "farms": farms,
        "metrics": {
            "farm_count": active_farm_count,
            "crop_cycle_count": crop_cycles,
            "activity_count": active_activities,
            "harvest_count": harvest_records,
            "expense_total": float(expense_total or 0),
            "income_total": float(income_total or 0),
        },
        "recent_activity": frappe.get_all(
            "Harvest Record",
            filters={"farmer": farmer},
            fields=["name", "farm", "harvest_date", "total_quantity"],
            order_by="creation desc",
            limit_page_length=5,
        ),
    }


@frappe.whitelist()
def get_current_farmer_context():
    user = frappe.session.user
    farmer = _resolve_farmer_for_portal(user)

    return {
        "user": user,
        "farmer": farmer,
        "farmer_name": frappe.db.get_value("Farmer", farmer, "farmer_name"),
    }
