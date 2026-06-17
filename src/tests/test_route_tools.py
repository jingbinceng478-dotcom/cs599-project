from src.tools.route_tools import estimate_travel_time


def test_estimate_known_route():
    result = estimate_travel_time("武汉", "长沙")
    assert result["duration_minutes"] == 100
    assert result["fallback_used"] is False


def test_estimate_unknown_route_fallback():
    result = estimate_travel_time("哈尔滨", "三亚")
    assert result["fallback_used"] is True
    assert result["duration_minutes"] > 0

