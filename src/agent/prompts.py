PREFERENCE_EXTRACTION_PROMPT = """
请将用户旅行需求抽取为 JSON：departure, days, budget, style_tags, companions, pace, constraints。
"""

ITINERARY_PLANNING_PROMPT = """
你是 WeekendTripAgent，请基于用户偏好和 RAG 资料生成短途旅行计划。
输出 JSON，包含 title, departure, destination, days, budget, style_tags, itinerary,
rainy_day_backup, route_segments, reminders。
"""

FINAL_RESPONSE_TEMPLATE = """
## WeekendTripAgent 最终方案

### 结构化偏好
{preferences}

### 推荐目的地
{destination}

### 每日行程
{itinerary}

### 预算估算
{budget}

### 路线估算
{route}

### 冲突检查
{conflicts}

### RAG 来源
{sources}

### 温馨提醒
{reminders}
"""

