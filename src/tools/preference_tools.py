import json
import re
from typing import Any

from src import config


CITY_NAMES = [
    "北京", "上海", "成都", "重庆", "西安", "杭州", "南京", "武汉",
    "长沙", "厦门", "青岛", "苏州", "广州", "深圳", "天津", "乌镇", "华山",
]
STYLE_KEYWORDS = {
    "美食": ["美食", "吃", "小吃", "火锅", "夜市"],
    "拍照": ["拍照", "打卡", "出片", "摄影"],
    "自然": ["自然", "风景", "山", "海", "湖", "公园"],
    "历史": ["历史", "文化", "博物馆", "古都", "古镇"],
    "夜景": ["夜景", "夜生活", "晚上"],
    "低预算": ["预算不高", "低预算", "省钱", "穷游", "预算有限"],
    "轻松": ["轻松", "不想太累", "慢节奏", "休闲", "安静"],
    "购物": ["购物", "商场", "买东西"],
}


def _default_preferences() -> dict:
    return {
        "departure": "unknown",
        "days": 2,
        "budget": 1000,
        "style_tags": [],
        "companions": "朋友",
        "pace": "适中",
        "constraints": [],
    }


def _extract_json(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def _call_deepseek_for_preferences(user_input: str) -> dict:
    from openai import OpenAI

    client = OpenAI(
        api_key=config.DEEPSEEK_API_KEY,
        base_url=config.DEEPSEEK_BASE_URL,
        timeout=20,
    )
    prompt = f"""
你是旅游需求结构化抽取器。请只输出 JSON，不要输出 Markdown。
字段：
departure, days, budget, style_tags, companions, pace, constraints。
无法判断时使用 unknown 或合理默认值。
用户输入：{user_input}
"""
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    content = response.choices[0].message.content or "{}"
    return _extract_json(content)


def _parse_days(text: str) -> int:
    cn_days = {"一天": 1, "一日": 1, "两天": 2, "二天": 2, "三天": 3, "四天": 4}
    for token, value in cn_days.items():
        if token in text:
            return value
    match = re.search(r"(\d+)\s*(天|日)", text)
    if match:
        return int(match.group(1))
    if "周末" in text:
        return 2
    return 2


def _parse_budget(text: str) -> int:
    match = re.search(r"预算\s*([0-9]+)", text)
    if not match:
        match = re.search(r"([0-9]+)\s*(元|块)", text)
    if match:
        return int(match.group(1))
    if any(word in text for word in ["预算不高", "低预算", "预算有限", "省钱", "穷游"]):
        return 800
    return 1000


def _parse_departure(text: str) -> str:
    for city in CITY_NAMES:
        if f"从{city}" in text or f"{city}出发" in text:
            return city
    for city in CITY_NAMES:
        if city in text:
            return city
    return "unknown"


def _parse_tags(text: str) -> list[str]:
    tags: list[str] = []
    for tag, keywords in STYLE_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            tags.append(tag)
    if _parse_budget(text) <= 900 and "低预算" not in tags:
        tags.append("低预算")
    if any(word in text for word in ["不想太累", "轻松", "慢节奏"]) and "轻松" not in tags:
        tags.append("轻松")
    return tags


def _parse_companions(text: str) -> str:
    if any(word in text for word in ["一个人", "独自", "自己"]):
        return "独自"
    if any(word in text for word in ["情侣", "对象", "男朋友", "女朋友"]):
        return "情侣"
    if any(word in text for word in ["家庭", "家人", "父母"]):
        return "家庭"
    if "朋友" in text or "同学" in text:
        return "朋友"
    return "朋友"


def _parse_pace(text: str) -> str:
    if any(word in text for word in ["不想太累", "轻松", "慢节奏", "安静"]):
        return "轻松"
    if any(word in text for word in ["紧凑", "多玩", "特种兵", "尽量多"]):
        return "紧凑"
    return "适中"


def _parse_constraints(text: str) -> list[str]:
    constraints = []
    for keyword in ["不想太累", "雨天备选", "下雨", "预算有限", "不想排队", "安全"]:
        if keyword in text:
            constraints.append(keyword)
    if "下雨" in constraints and "雨天备选" not in constraints:
        constraints.append("雨天备选")
    return constraints


def _rule_based_extract(user_input: str) -> dict:
    data = _default_preferences()
    data.update(
        {
            "departure": _parse_departure(user_input),
            "days": _parse_days(user_input),
            "budget": _parse_budget(user_input),
            "style_tags": _parse_tags(user_input),
            "companions": _parse_companions(user_input),
            "pace": _parse_pace(user_input),
            "constraints": _parse_constraints(user_input),
        }
    )
    return data


def _normalize_preferences(raw: dict, fallback: dict) -> dict:
    data = _default_preferences()
    data.update(fallback or {})
    cleaned = {}
    for key, value in (raw or {}).items():
        if value in [None, "", "unknown", "未知"]:
            continue
        cleaned[key] = value
    data.update(cleaned)
    try:
        data["days"] = int(data.get("days") or fallback.get("days", 2))
    except (TypeError, ValueError):
        data["days"] = fallback.get("days", 2)
    try:
        data["budget"] = int(data.get("budget") or fallback.get("budget", 1000))
    except (TypeError, ValueError):
        data["budget"] = fallback.get("budget", 1000)
    if isinstance(data.get("style_tags"), str):
        data["style_tags"] = [data["style_tags"]]
    if isinstance(data.get("constraints"), str):
        data["constraints"] = [data["constraints"]]
    data["style_tags"] = list(dict.fromkeys((fallback.get("style_tags") or []) + (data.get("style_tags") or [])))
    data["constraints"] = list(dict.fromkeys((fallback.get("constraints") or []) + (data.get("constraints") or [])))
    pace = str(data.get("pace", "适中"))
    if pace in ["慢", "慢节奏", "休闲", "不累"]:
        data["pace"] = "轻松"
    elif pace in ["快", "高强度", "特种兵"]:
        data["pace"] = "紧凑"
    elif pace not in ["轻松", "适中", "紧凑"]:
        data["pace"] = fallback.get("pace", "适中")
    return data


def extract_preferences(user_input: str) -> dict:
    """Extract structured trip preferences with LLM first and rule fallback."""
    fallback = _rule_based_extract(user_input or "")
    if config.MOCK_MODE or not config.DEEPSEEK_API_KEY:
        return fallback
    try:
        llm_result = _call_deepseek_for_preferences(user_input)
        return _normalize_preferences(llm_result, fallback)
    except Exception:
        return fallback
