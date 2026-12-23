import frappe

from agritrace_tz.agritrace_tz.farmer_portal import get_farmer_portal_context


def get_context(context):
    portal_context = get_farmer_portal_context("/my-farms", "My Farms")
    context.current_user = portal_context["current_user"]
    context.current_farmer = portal_context["current_farmer"]
    context.farmer_name = portal_context["farmer_name"]
    context.page_title = portal_context["page_title"]
    context.no_cache = 1
    context.full_width = True
    context.farms = frappe.get_list(
        "Farm",
        filters={"farmer": context.current_farmer},
        fields=[
            "name", "farm_name", "farm_code", "status", "location", "district",
            "region", "total_size", "area_unit", "ownership_type", "registration_date",
        ],
        order_by="farm_name asc",
        limit_page_length=0,
    )
