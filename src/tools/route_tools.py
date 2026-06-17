from src import config
from src.tools.data_loader import load_json


def estimate_travel_time(from_place: str, to_place: str) -> dict:
    routes = load_json(config.MOCK_DATA_DIR, "city_routes.json")
    for route in routes:
        same_direction = route["from"] == from_place and route["to"] == to_place
        reverse = route["from"] == to_place and route["to"] == from_place
        if same_direction or reverse:
            return {
                "from": from_place,
                "to": to_place,
                "transport_type": route["transport_type"],
                "duration_minutes": route["duration_minutes"],
                "estimated_cost": route["estimated_cost"],
                "notes": route["notes"],
                "fallback_used": False,
            }
    return {
        "from": from_place,
        "to": to_place,
        "transport_type": "高铁/市内公共交通",
        "duration_minutes": 150,
        "estimated_cost": 120,
        "notes": "未命中 mock 路线库，使用课程演示估算值。",
        "fallback_used": True,
    }

