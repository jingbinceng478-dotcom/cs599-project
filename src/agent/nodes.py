import json
import re
from typing import Any

from src import config
from src.agent.prompts import FINAL_RESPONSE_TEMPLATE, ITINERARY_PLANNING_PROMPT
from src.agent.state import AgentState, ensure_state_defaults
from src.db.database import save_preferences
from src.rag.retriever import retrieve_travel_knowledge
from src.tools.budget_tools import calculate_budget
from src.tools.conflict_tools import check_itinerary_conflicts
from src.tools.data_loader import load_json
from src.tools.history_tools import save_trip_plan
from src.tools.preference_tools import CITY_NAMES, extract_preferences
from src.tools.route_tools import estimate_travel_time


def _log(state: AgentState, message: str) -> None:
    state.setdefault("logs", []).append(message)


def _safe_json_from_text(text: str) -> dict:
    match = re.search(r"\{.*\}", text or "", re.S)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def _detect_destination(user_input: str, preferences: dict, rag_results: dict) -> str:
    departure = preferences.get("departure")
    for city in CITY_NAMES:
        if city != departure and city in user_input:
            return city
    source_text = " ".join(rag_results.get("sources", []))
    if departure == "武汉":
        return "长沙"
    if departure == "上海":
        return "苏州" if "水乡" in user_input or "江南" in user_input else "杭州"
    if departure == "成都":
        return "重庆"
    if departure == "北京":
        return "天津" if "短途" in source_text else "北京"
    if departure == "杭州":
        return "杭州"
    return departure if departure != "unknown" else "成都"


def _sanitize_city(value: Any, fallback: str) -> str:
    text = str(value or "").strip()
    for city in CITY_NAMES:
        if city in text:
            return city
    return fallback


def _as_text_list(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def _has_valid_itinerary(plan: dict) -> bool:
    itinerary = plan.get("itinerary")
    if not isinstance(itinerary, list) or not itinerary:
        return False
    for day in itinerary:
        if not isinstance(day, dict):
            return False
        activities = day.get("activities")
        if not isinstance(activities, list) or not activities:
            return False
        if not any(isinstance(item, dict) and item.get("name") for item in activities):
            return False
    return True


def _build_itinerary(destination: str, style_tags: list[str], days: int, pace: str) -> list[dict]:
    activities = _select_activities(destination, style_tags, days, pace)
    per_day = 2 if pace == "轻松" else 3
    itinerary = []
    for day_idx in range(days):
        day_activities = activities[day_idx * per_day : (day_idx + 1) * per_day] or activities[:1]
        itinerary.append(
            {
                "day": day_idx + 1,
                "theme": f"{destination}{'轻松' if pace == '轻松' else '经典'}体验",
                "activities": day_activities,
                "notes": "保留弹性休息时间，具体开放情况以出行当天官方信息为准。",
            }
        )
    return itinerary


def _normalize_plan(raw_plan: dict, template: dict, preferences: dict) -> dict:
    """Keep useful LLM fields but enforce the internal plan schema."""
    plan = dict(template)
    for key in ["title", "destination", "style_tags", "rainy_day_backup", "reminders"]:
        if raw_plan.get(key):
            plan[key] = raw_plan[key]

    plan["departure"] = _sanitize_city(plan.get("departure"), template.get("departure", "unknown"))
    plan["destination"] = _sanitize_city(plan.get("destination"), template.get("destination", "unknown"))
    plan["days"] = int(template.get("days") or 2)
    plan["budget"] = int(template.get("budget") or 1000)
    plan["style_tags"] = _as_text_list(plan.get("style_tags")) or template.get("style_tags", [])
    plan["rainy_day_backup"] = _as_text_list(plan.get("rainy_day_backup"))
    plan["reminders"] = _as_text_list(plan.get("reminders")) or template.get("reminders", [])

    if _has_valid_itinerary(raw_plan):
        plan["itinerary"] = raw_plan["itinerary"]
    elif plan["destination"] != template.get("destination"):
        plan["itinerary"] = _build_itinerary(
            plan["destination"],
            plan.get("style_tags", []),
            plan["days"],
            preferences.get("pace", "适中"),
        )
    else:
        plan["itinerary"] = template["itinerary"]

    if not plan.get("title"):
        plan["title"] = template["title"]
    return plan


def _select_activities(destination: str, style_tags: list[str], days: int, pace: str) -> list[dict]:
    attractions = load_json(config.MOCK_DATA_DIR, "attractions.json")
    candidates = [item for item in attractions if item["city"] == destination]
    if not candidates:
        candidates = attractions[:]
    def score(item: dict) -> int:
        tags = set(item.get("tags", []))
        return len(tags.intersection(style_tags)) * 3 + (1 if item.get("rainy_day_friendly") else 0)
    candidates = sorted(candidates, key=score, reverse=True)
    per_day = 2 if pace == "轻松" else 3
    selected = candidates[: max(days * per_day, 1)]
    return selected


def _template_plan(state: AgentState) -> dict:
    preferences = state.get("preferences", {})
    destination = _detect_destination(state.get("user_input", ""), preferences, state.get("rag_results", {}))
    days = int(preferences.get("days") or 2)
    style_tags = preferences.get("style_tags", []) or ["休闲"]
    pace = preferences.get("pace", "适中")
    itinerary = _build_itinerary(destination, style_tags, days, pace)
    route = estimate_travel_time(preferences.get("departure", "unknown"), destination)
    return {
        "title": f"{destination}{days}天周末短途旅行方案",
        "departure": preferences.get("departure", "unknown"),
        "destination": destination,
        "days": days,
        "budget": int(preferences.get("budget") or 1000),
        "style_tags": style_tags,
        "budget_profile": "low_budget" if int(preferences.get("budget") or 1000) <= 900 else "medium_budget",
        "itinerary": itinerary,
        "rainy_day_backup": ["博物馆/展馆", "商场与室内街区", "本地特色餐厅"] if "雨天备选" in preferences.get("constraints", []) or "下雨" in state.get("user_input", "") else [],
        "route_segments": [route],
        "reminders": [
            "本项目数据为课程模拟数据，不代表实时价格、营业时间或交通情况。",
            "学生出行建议预留机动预算，并提前确认车票和住宿政策。",
        ],
    }


def _llm_plan(state: AgentState) -> dict:
    from openai import OpenAI

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL, timeout=30)
    payload = {
        "preferences": state.get("preferences", {}),
        "rag_results": state.get("rag_results", {}),
        "user_input": state.get("user_input", ""),
    }
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": ITINERARY_PLANNING_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        temperature=0.2,
    )
    return _safe_json_from_text(response.choices[0].message.content or "{}")


def preference_extract_node(state: AgentState) -> AgentState:
    state = ensure_state_defaults(state)
    try:
        state["preferences"] = extract_preferences(state.get("user_input", ""))
        save_preferences(state.get("user_id", "demo_user"), state["preferences"])
        pref = state["preferences"]
        _log(state, f"[偏好提取] 已提取出发地={pref.get('departure')}，预算={pref.get('budget')}，天数={pref.get('days')}，节奏={pref.get('pace')}")
    except Exception as exc:
        state["errors"].append(str(exc))
        state["preferences"] = {"departure": "unknown", "days": 2, "budget": 1000, "style_tags": [], "companions": "朋友", "pace": "适中", "constraints": []}
        _log(state, "[偏好提取] 失败，已使用默认偏好兜底")
    return state


def destination_retrieval_node(state: AgentState) -> AgentState:
    state = ensure_state_defaults(state)
    try:
        query = state.get("user_input", "") + " " + json.dumps(state.get("preferences", {}), ensure_ascii=False)
        state["rag_results"] = retrieve_travel_knowledge(query, top_k=4)
        count = len(state["rag_results"].get("sources", []))
        mode = "关键词兜底" if state["rag_results"].get("fallback_used") else state["rag_results"].get("embedding_provider", "embedding")
        _log(state, f"[RAG检索] 命中 {count} 个文档，检索模式={mode}")
    except Exception as exc:
        state["errors"].append(str(exc))
        state["rag_results"] = {"query": state.get("user_input", ""), "results": [], "sources": [], "fallback_used": True}
        _log(state, "[RAG检索] 检索失败，已进入空结果兜底")
    return state


def itinerary_plan_node(state: AgentState) -> AgentState:
    state = ensure_state_defaults(state)
    if not config.MOCK_MODE and config.DEEPSEEK_API_KEY:
        try:
            plan = _llm_plan(state)
            if not plan:
                raise ValueError("LLM returned empty plan")
            template = _template_plan(state)
            state["draft_plan"] = _normalize_plan(plan, template, state.get("preferences", {}))
            _log(state, f"[行程生成] 已调用 DeepSeek 生成 {state['draft_plan'].get('days')} 天行程")
            return state
        except Exception as exc:
            state["errors"].append(str(exc))
            _log(state, "DeepSeek API 调用失败，已切换到 mock fallback")
    state["draft_plan"] = _template_plan(state)
    _log(state, f"[行程生成] 已使用模板化 mock 逻辑生成 {state['draft_plan'].get('days')} 天行程")
    return state


def budget_check_node(state: AgentState) -> AgentState:
    state = ensure_state_defaults(state)
    plan = state.get("draft_plan", {})
    state["budget_result"] = calculate_budget(plan, int(state.get("preferences", {}).get("budget") or plan.get("budget") or 1000))
    state["draft_plan"]["budget_result"] = state["budget_result"]
    status = "预算内" if state["budget_result"].get("within_budget") else "超预算"
    _log(state, f"[预算检查] 预计花费 {state['budget_result'].get('estimated_total')} 元，{status}")
    return state


def route_check_node(state: AgentState) -> AgentState:
    state = ensure_state_defaults(state)
    plan = state.get("draft_plan", {})
    route = estimate_travel_time(plan.get("departure", "unknown"), plan.get("destination", "unknown"))
    state["route_result"] = route
    state["draft_plan"]["route_segments"] = [route]
    source = "fallback 估算" if route.get("fallback_used") else "city_routes.json"
    _log(state, f"[路线估算] 使用 {source} 估算交通时间：{route.get('duration_minutes')} 分钟")
    return state


def conflict_check_node(state: AgentState) -> AgentState:
    state = ensure_state_defaults(state)
    state["conflict_result"] = check_itinerary_conflicts(state.get("draft_plan", {}), state.get("preferences", {}))
    if state["conflict_result"].get("has_conflict"):
        _log(state, f"[冲突检查] 发现 {len(state['conflict_result'].get('issues', []))} 个问题")
    else:
        _log(state, "[冲突检查] 无明显冲突")
    return state


def save_plan_node(state: AgentState) -> AgentState:
    state = ensure_state_defaults(state)
    try:
        state["save_result"] = save_trip_plan(state.get("user_id", "demo_user"), state.get("draft_plan", {}))
        _log(state, f"[历史保存] 已保存到 SQLite，plan_id={state['save_result'].get('plan_id')}")
    except Exception as exc:
        state["errors"].append(str(exc))
        state["save_result"] = {"saved": False, "error": str(exc)}
        _log(state, "[历史保存] 保存失败，但流程继续")
    return state


def _format_itinerary(plan: dict) -> str:
    lines = []
    for day in plan.get("itinerary", []):
        names = "、".join(
            item.get("name", "活动") for item in day.get("activities", []) if isinstance(item, dict)
        )
        lines.append(f"- Day {day.get('day')}: {day.get('theme', '主题体验')} - {names}")
    return "\n".join(lines) or "暂无行程。"


def _format_preferences(preferences: dict) -> str:
    tags = "、".join(preferences.get("style_tags", [])) or "未指定"
    constraints = "、".join(preferences.get("constraints", [])) or "无特别限制"
    return (
        f"- 出发地：{preferences.get('departure', 'unknown')}\n"
        f"- 天数：{preferences.get('days', 2)} 天\n"
        f"- 预算：{preferences.get('budget', 0)} 元\n"
        f"- 偏好：{tags}\n"
        f"- 同行：{preferences.get('companions', '朋友')}\n"
        f"- 节奏：{preferences.get('pace', '适中')}\n"
        f"- 限制：{constraints}"
    )


def _format_budget(budget: dict) -> str:
    breakdown = budget.get("breakdown", {})
    parts = "，".join(f"{key}: {value} 元" for key, value in breakdown.items())
    status = "预算内" if budget.get("within_budget") else "可能超预算"
    return (
        f"- 预计总额：{budget.get('estimated_total', 0)} 元 / 用户预算：{budget.get('budget', 0)} 元\n"
        f"- 状态：{status}\n"
        f"- 分项：{parts}\n"
        f"- 建议：{budget.get('suggestion', '')}"
    )


def _format_route(route: dict) -> str:
    return (
        f"- 路线：{route.get('from', 'unknown')} → {route.get('to', 'unknown')}\n"
        f"- 方式：{route.get('transport_type', '公共交通')}\n"
        f"- 用时：{route.get('duration_minutes', 0)} 分钟\n"
        f"- 费用：约 {route.get('estimated_cost', 0)} 元\n"
        f"- 备注：{route.get('notes', '')}"
    )


def final_response_node(state: AgentState) -> AgentState:
    state = ensure_state_defaults(state)
    plan = state.get("draft_plan", {})
    conflict = state.get("conflict_result", {})
    conflict_text = "无明显冲突" if not conflict.get("has_conflict") else "；".join(conflict.get("issues", []))
    state["final_answer"] = FINAL_RESPONSE_TEMPLATE.format(
        preferences=_format_preferences(state.get("preferences", {})),
        destination=plan.get("destination", "unknown"),
        itinerary=_format_itinerary(plan),
        budget=_format_budget(state.get("budget_result", {})),
        route=_format_route(state.get("route_result", {})),
        conflicts=conflict_text,
        sources="、".join(state.get("rag_results", {}).get("sources", [])) or "无",
        reminders="\n".join(f"- {item}" for item in plan.get("reminders", [])),
    )
    _log(state, "[最终输出] 已生成最终结构化回答并附带 RAG 来源")
    return state
