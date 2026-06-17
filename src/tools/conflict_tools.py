def check_itinerary_conflicts(plan: dict, preferences: dict) -> dict:
    issues: list[str] = []
    suggestions: list[str] = []
    pace = preferences.get("pace", "适中")
    days = int(preferences.get("days") or plan.get("days") or 2)

    budget_result = plan.get("budget_result", {})
    if budget_result and not budget_result.get("within_budget", True):
        issues.append("预算超出用户设定。")
        suggestions.append("减少收费景点、选择低预算住宿或缩短跨城交通。")

    max_activities = 2 if pace == "轻松" else 3 if pace == "适中" else 4
    for day in plan.get("itinerary", []):
        activity_count = len(day.get("activities", []))
        if activity_count > max_activities:
            issues.append(f"第 {day.get('day')} 天活动数量偏多。")
            suggestions.append("合并相邻景点，保留一个可替换项目。")

    for segment in plan.get("route_segments", []):
        if int(segment.get("duration_minutes", 0) or 0) > 240:
            issues.append("存在单段交通时间过长的问题。")
            suggestions.append("优先选择同城或邻近城市目的地。")

    plan_tags = set(plan.get("style_tags", []))
    wanted_tags = set(preferences.get("style_tags", []))
    if wanted_tags and plan_tags and not wanted_tags.intersection(plan_tags):
        issues.append("行程标签与用户偏好匹配度不足。")
        suggestions.append("重新加入用户偏好的主题活动。")

    constraints = preferences.get("constraints", [])
    wants_rain = "下雨" in constraints or "雨天备选" in constraints
    if wants_rain and not plan.get("rainy_day_backup"):
        issues.append("用户关心雨天安排，但计划缺少雨天备选。")
        suggestions.append("增加博物馆、展馆、商场或室内街区。")

    if pace == "轻松":
        total_activities = sum(len(day.get("activities", [])) for day in plan.get("itinerary", []))
        if total_activities > days * 2:
            issues.append("用户希望轻松，但总活动量偏高。")
            suggestions.append("每日控制在 1-2 个核心点位。")

    return {
        "has_conflict": bool(issues),
        "issues": issues,
        "suggestions": list(dict.fromkeys(suggestions)),
    }

