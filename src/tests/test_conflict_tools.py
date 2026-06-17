from src.tools.conflict_tools import check_itinerary_conflicts


def test_conflict_detects_too_many_activities_for_easy_pace():
    plan = {
        "days": 1,
        "itinerary": [{"day": 1, "activities": [{"name": "A"}, {"name": "B"}, {"name": "C"}]}],
        "route_segments": [],
        "budget_result": {"within_budget": True},
        "style_tags": ["美食"],
    }
    result = check_itinerary_conflicts(plan, {"days": 1, "pace": "轻松", "style_tags": ["美食"]})
    assert result["has_conflict"] is True


def test_conflict_requires_rain_backup():
    plan = {
        "days": 2,
        "itinerary": [{"day": 1, "activities": [{"name": "A"}]}],
        "route_segments": [],
        "budget_result": {"within_budget": True},
        "style_tags": ["拍照"],
    }
    result = check_itinerary_conflicts(plan, {"pace": "轻松", "constraints": ["雨天备选"], "style_tags": ["拍照"]})
    assert result["has_conflict"] is True
    assert any("雨天" in issue for issue in result["issues"])

