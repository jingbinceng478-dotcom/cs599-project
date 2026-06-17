from src.tools.preference_tools import extract_preferences


def test_extract_preferences_wuhan_food_photo():
    data = extract_preferences("我从武汉出发，周末两天，预算800元，喜欢美食和拍照，不想太累。")
    assert data["departure"] == "武汉"
    assert data["days"] == 2
    assert data["budget"] == 800
    assert "美食" in data["style_tags"]
    assert data["pace"] == "轻松"


def test_extract_preferences_solo_beijing_safety():
    data = extract_preferences("我一个人从北京出发，周末两天，预算1000元，喜欢历史文化和博物馆，希望安全一些。")
    assert data["departure"] == "北京"
    assert data["companions"] == "独自"
    assert "历史" in data["style_tags"]
    assert "安全" in data["constraints"]

