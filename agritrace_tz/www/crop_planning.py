import frappe

from agritrace_tz.agritrace_tz.farmer_portal import get_farmer_portal_context


def get_context(context):
    portal_context = get_farmer_portal_context("/crop-planning", "Crop Planning")
    context.current_user = portal_context["current_user"]
    context.current_farmer = portal_context["current_farmer"]
    context.farmer_name = portal_context["farmer_name"]
    context.page_title = portal_context["page_title"]
    context.no_cache = 1
    context.full_width = True
    context.crop_cycles = frappe.get_list(
        "Crop Cycle",
        filters={"farmer": context.current_farmer},
        fields=[
            "name", "crop_cycle_name", "farm", "plot", "crop", "agricultural_season",
            "planting_date", "expected_harvest_date", "actual_harvest_date", "status",
            "cultivated_area", "cultivated_area_unit",
        ],
        order_by="planting_date desc, name asc",
        limit_page_length=0,
    )
    context.cycle_farms = sorted({cycle.farm for cycle in context.crop_cycles if cycle.farm})
