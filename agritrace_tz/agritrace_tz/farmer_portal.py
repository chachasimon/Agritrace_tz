import frappe

from agritrace_tz.agritrace_tz.permission import get_linked_farmer, is_privileged_user


def ensure_farmer_portal_access(page_path, user=None):
    """Redirect Guest or non-Farmer users away from protected portal pages."""
    user = user or frappe.session.user

    if not user or user == "Guest":
        frappe.redirect(f"/login?redirect-to={page_path}")

    roles = frappe.get_roles(user)

    if not (is_privileged_user(user) or "Farmer" in roles):
        frappe.redirect("/")

    farmer = get_linked_farmer(user)
    if not farmer:
        frappe.throw(
            "Your user account is not linked to a Farmer record.",
            frappe.PermissionError,
        )

    return farmer


def get_farmer_portal_context(page_path, page_title=None):
    user = frappe.session.user
    farmer = ensure_farmer_portal_access(page_path, user)

    context = {
        "current_user": user,
        "current_farmer": farmer,
        "farmer_name": frappe.db.get_value("Farmer", farmer, "farmer_name") if farmer else None,
        "page_title": page_title or "Farmer portal",
    }

    if farmer:
        context["current_farmer_name"] = context["farmer_name"] or farmer

    return context
