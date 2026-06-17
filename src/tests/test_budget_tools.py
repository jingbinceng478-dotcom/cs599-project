from src.tools.budget_tools import calculate_budget


def test_calculate_budget_within_budget():
    plan = {"days": 2, "route_segments": [{"estimated_cost": 165}], "itinerary": []}
    result = calculate_budget(plan, 900)
    assert result["estimated_total"] <= 900
    assert result["within_budget"] is True
    assert set(result["breakdown"]) == {"hotel", "food", "transport", "tickets", "other"}


def test_calculate_budget_over_budget():
    plan = {
        "days": 3,
        "budget_profile": "comfortable",
        "route_segments": [{"estimated_cost": 500}],
        "itinerary": [],
    }
    result = calculate_budget(plan, 800)
    assert result["within_budget"] is False
    assert "超出预算" in result["suggestion"]

