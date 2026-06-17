from src import config
from src.tools.data_loader import load_json


def _profile_for_budget(budget: int) -> str:
    if budget <= 900:
        return "low_budget"
    if budget <= 1500:
        return "medium_budget"
    return "comfortable"


def calculate_budget(plan: dict, budget: int) -> dict:
    days = int(plan.get("days") or 2)
    nights = max(days - 1, 0)
    profiles = load_json(config.MOCK_DATA_DIR, "cost_profiles.json")
    profile_name = plan.get("budget_profile") or _profile_for_budget(int(budget or 1000))
    profile = profiles.get(profile_name, profiles.get("medium_budget", {}))

    route_cost = 0
    for item in plan.get("route_segments", []):
        route_cost += int(item.get("estimated_cost", 0) or 0)

    ticket_cost = 0
    for day in plan.get("itinerary", []):
        for attraction in day.get("activities", []):
            ticket_cost += int(attraction.get("ticket_cost", 0) or 0)

    breakdown = {
        "hotel": int(profile.get("hotel_per_night", 180)) * nights,
        "food": int(profile.get("food_per_day", 90)) * days,
        "transport": int(profile.get("local_transport_per_day", 40)) * days + route_cost,
        "tickets": ticket_cost or int(profile.get("ticket_per_day", 60)) * days,
        "other": int(profile.get("other_per_day", 30)) * days,
    }
    estimated_total = sum(breakdown.values())
    within_budget = estimated_total <= int(budget or 0)
    if within_budget and int(budget or 0) - estimated_total < 100:
        suggestion = "预算基本充足，但建议预留 50-100 元机动费用。"
    elif within_budget:
        suggestion = "预算较充足，可以保留弹性时间或增加一项体验。"
    else:
        suggestion = "预计超出预算，建议减少收费景点、选择低预算住宿或压缩跨城交通。"
    return {
        "estimated_total": estimated_total,
        "budget": int(budget or 0),
        "within_budget": within_budget,
        "breakdown": breakdown,
        "suggestion": suggestion,
    }

