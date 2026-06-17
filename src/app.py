import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from src import config
from src.agent.graph import run_agent
from src.db.database import init_db
from src.tools.history_tools import list_trip_history


EXAMPLES = [
    "我从武汉出发，周末两天，预算800元，喜欢美食和拍照，不想太累。",
    "我从上海出发，周末想去江南水乡，两天一夜，预算1200元，喜欢拍照和安静的地方。",
    "我从成都出发，想两天去重庆吃美食看夜景，预算1000元，和朋友一起，节奏适中。",
    "我一个人从北京出发，周末两天，预算1000元，喜欢历史文化和博物馆，希望安全一些。",
    "如果下雨，我从杭州出发还有什么适合的短途旅行方案？",
]

WORKFLOW_STEPS = [
    ("偏好提取", "提取出发地、预算、天数与偏好"),
    ("RAG 检索", "检索本地旅游知识库"),
    ("行程生成", "生成结构化候选行程"),
    ("预算检查", "调用预算估算工具"),
    ("路线估算", "调用路线时间工具"),
    ("冲突检查", "检查预算、节奏与雨天备选"),
    ("历史保存", "保存用户偏好和历史行程"),
    ("最终输出", "保存历史并生成方案"),
]


def _escape(value) -> str:
    return html.escape(str(value if value is not None else ""))


def _as_list(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def _inject_style() -> None:
    st.markdown(
        """
        <style>
        :root {
            --blue: #2563EB;
            --blue-soft: #EFF6FF;
            --orange: #F97316;
            --green: #22C55E;
            --yellow: #F59E0B;
            --red: #EF4444;
            --ink: #0F172A;
            --muted: #64748B;
            --line: #E2E8F0;
            --soft: #F8FAFC;
            --card: #FFFFFF;
        }
        .block-container {
            max-width: 1240px;
            padding-top: 1.6rem;
            padding-bottom: 3rem;
        }
        [data-testid="stSidebar"] {
            background: #FFFFFF;
            border-right: 1px solid var(--line);
            min-width: 260px;
            max-width: 300px;
        }
        .hero {
            background:
                radial-gradient(circle at 88% 18%, rgba(249,115,22,.13), transparent 24%),
                linear-gradient(135deg, #F8FBFF 0%, #FFFFFF 58%, #EFF6FF 100%);
            border: 1px solid #DBEAFE;
            border-radius: 18px;
            padding: 28px 30px;
            box-shadow: 0 14px 36px rgba(15,23,42,.06);
            margin-bottom: 18px;
        }
        .hero-kicker {
            color: var(--blue);
            font-weight: 750;
            font-size: .86rem;
            margin-bottom: .45rem;
        }
        .hero-title {
            color: var(--ink);
            font-size: 2.65rem;
            line-height: 1.05;
            font-weight: 850;
            margin-bottom: .45rem;
            letter-spacing: 0;
        }
        .hero-subtitle {
            color: #334155;
            font-size: 1.1rem;
            font-weight: 620;
            margin-bottom: .65rem;
        }
        .hero-copy {
            color: var(--muted);
            max-width: 880px;
            line-height: 1.7;
            margin-bottom: .9rem;
        }
        .tag {
            display: inline-block;
            border: 1px solid #BFDBFE;
            background: var(--blue-soft);
            color: #1D4ED8;
            border-radius: 999px;
            padding: .26rem .66rem;
            margin: .16rem .24rem .16rem 0;
            font-size: .82rem;
            font-weight: 650;
            white-space: nowrap;
        }
        .tag.orange {
            border-color: #FED7AA;
            background: #FFF7ED;
            color: #C2410C;
        }
        .status-card {
            border: 1px solid var(--line);
            background: var(--card);
            border-radius: 14px;
            padding: .95rem 1rem;
            box-shadow: 0 8px 24px rgba(15,23,42,.045);
            min-height: 88px;
        }
        .status-label {
            color: var(--muted);
            font-size: .78rem;
            font-weight: 700;
            margin-bottom: .25rem;
        }
        .status-value {
            color: var(--ink);
            font-size: 1rem;
            font-weight: 780;
            line-height: 1.35;
        }
        .section-heading {
            color: var(--ink);
            font-size: 1.28rem;
            font-weight: 820;
            margin: 1.55rem 0 .8rem;
        }
        .section-caption {
            color: var(--muted);
            margin-top: -.35rem;
            margin-bottom: .75rem;
            font-size: .9rem;
        }
        .card {
            border: 1px solid var(--line);
            background: var(--card);
            border-radius: 16px;
            padding: 1.05rem 1.1rem;
            box-shadow: 0 10px 28px rgba(15,23,42,.045);
        }
        .input-card {
            border: 1px solid #DBEAFE;
            background: #FFFFFF;
            border-radius: 16px;
            padding: 1.05rem 1.1rem 1.2rem;
            box-shadow: 0 12px 28px rgba(37,99,235,.07);
            margin-bottom: .5rem;
        }
        .metric-card {
            border: 1px solid var(--line);
            background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
            border-radius: 16px;
            padding: 1rem 1.05rem;
            box-shadow: 0 10px 24px rgba(15,23,42,.045);
            min-height: 118px;
        }
        .metric-icon {
            font-size: 1.2rem;
            margin-bottom: .3rem;
        }
        .metric-label {
            color: var(--muted);
            font-size: .78rem;
            font-weight: 760;
            margin-bottom: .28rem;
        }
        .metric-value {
            color: var(--ink);
            font-size: 1.35rem;
            font-weight: 850;
            line-height: 1.18;
        }
        .metric-note {
            color: var(--muted);
            font-size: .82rem;
            line-height: 1.35;
            margin-top: .35rem;
        }
        .workflow-grid {
            display: grid;
            grid-template-columns: repeat(7, minmax(0, 1fr));
            gap: .65rem;
        }
        .workflow-step {
            position: relative;
            border: 1px solid var(--line);
            background: white;
            border-radius: 14px;
            padding: .85rem .75rem;
            min-height: 110px;
            box-shadow: 0 8px 22px rgba(15,23,42,.04);
        }
        .workflow-step.done {
            border-color: #BBF7D0;
            background: linear-gradient(180deg, #FFFFFF 0%, #F0FDF4 100%);
        }
        .workflow-step.fallback {
            border-color: #FDE68A;
            background: linear-gradient(180deg, #FFFFFF 0%, #FFFBEB 100%);
        }
        .workflow-step.waiting {
            background: #FFFFFF;
        }
        .workflow-index {
            width: 26px;
            height: 26px;
            border-radius: 999px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            background: var(--blue);
            color: white;
            font-size: .78rem;
            font-weight: 800;
            margin-bottom: .45rem;
        }
        .workflow-title {
            color: var(--ink);
            font-size: .92rem;
            font-weight: 800;
            margin-bottom: .25rem;
        }
        .workflow-desc {
            color: var(--muted);
            font-size: .78rem;
            line-height: 1.35;
        }
        .workflow-status {
            display: inline-block;
            margin-top: .55rem;
            color: #15803D;
            background: #DCFCE7;
            border-radius: 999px;
            padding: .13rem .48rem;
            font-size: .72rem;
            font-weight: 750;
        }
        .workflow-status.waiting {
            color: #64748B;
            background: #F1F5F9;
        }
        .workflow-status.fallback {
            color: #B45309;
            background: #FEF3C7;
        }
        .destination-title {
            color: var(--ink);
            font-size: 1.65rem;
            font-weight: 850;
            margin-bottom: .35rem;
        }
        .destination-grid {
            display: grid;
            grid-template-columns: 1.2fr .8fr;
            gap: 1rem;
        }
        .core-box {
            margin-top: .9rem;
            border: 1px solid #DBEAFE;
            background: #F8FBFF;
            border-radius: 12px;
            padding: .85rem .95rem;
        }
        .core-title {
            color: #0F172A;
            font-weight: 820;
            margin-bottom: .45rem;
        }
        .core-text {
            color: #334155;
            line-height: 1.78;
            font-size: .96rem;
        }
        .knowledge-hint {
            margin-top: .75rem;
            color: #64748B;
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: .65rem .75rem;
            line-height: 1.65;
            font-size: .88rem;
        }
        .timeline-day {
            border: 1px solid var(--line);
            background: white;
            border-radius: 16px;
            padding: 1rem 1.1rem;
            box-shadow: 0 10px 24px rgba(15,23,42,.04);
            margin-bottom: .8rem;
        }
        .timeline-day-title {
            color: var(--ink);
            font-size: 1rem;
            font-weight: 830;
            margin-bottom: .75rem;
        }
        .timeline-item {
            display: grid;
            grid-template-columns: 76px 1fr;
            gap: .85rem;
            padding: .65rem 0 .65rem .15rem;
            border-left: 2px solid #DBEAFE;
            margin-left: 34px;
        }
        .timeline-time {
            color: var(--blue);
            font-weight: 820;
            font-size: .9rem;
            margin-left: -34px;
        }
        .timeline-content {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: .65rem .8rem;
        }
        .timeline-place {
            color: var(--ink);
            font-weight: 780;
            margin-bottom: .18rem;
        }
        .timeline-meta {
            color: var(--muted);
            font-size: .82rem;
            line-height: 1.45;
        }
        .tool-card {
            border: 1px solid var(--line);
            background: white;
            border-radius: 16px;
            padding: 1rem;
            box-shadow: 0 10px 24px rgba(15,23,42,.04);
            min-height: 270px;
        }
        .tool-title {
            color: var(--ink);
            font-size: 1rem;
            font-weight: 820;
            margin-bottom: .55rem;
        }
        .log-box {
            border: 1px solid #CBD5E1;
            background: #0F172A;
            color: #E2E8F0;
            border-radius: 14px;
            padding: .85rem 1rem;
            max-height: 260px;
            overflow-y: auto;
            font-family: Consolas, Monaco, monospace;
            font-size: .84rem;
            line-height: 1.7;
        }
        .health-dialog-copy {
            color: #64748B;
            line-height: 1.65;
            margin: .15rem 0 1rem;
            font-size: .94rem;
        }
        .health-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: .85rem;
            margin-top: .35rem;
        }
        .health-card {
            border: 1px solid #E2E8F0;
            background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
            border-radius: 14px;
            padding: .9rem 1rem;
            box-shadow: 0 10px 24px rgba(15,23,42,.045);
            min-height: 92px;
        }
        .health-label {
            color: #64748B;
            font-size: .78rem;
            font-weight: 780;
            margin-bottom: .35rem;
        }
        .health-value {
            color: #0F172A;
            font-size: 1.28rem;
            line-height: 1.22;
            font-weight: 850;
            word-break: break-word;
        }
        .health-badge {
            display: inline-flex;
            align-items: center;
            gap: .35rem;
            border-radius: 999px;
            background: #EFF6FF;
            border: 1px solid #BFDBFE;
            color: #1D4ED8;
            font-size: .8rem;
            font-weight: 760;
            padding: .22rem .58rem;
            margin-bottom: .25rem;
        }
        div[data-testid="stButton"] button {
            border-radius: 10px;
            min-height: 2.55rem;
            font-weight: 760;
        }
        div[data-testid="stButton"] button[kind="primary"] {
            background: var(--blue);
            border-color: var(--blue);
        }
        textarea {
            border-radius: 12px !important;
        }
        @media (max-width: 900px) {
            .workflow-grid, .destination-grid, .health-grid {
                grid-template-columns: 1fr;
            }
            .hero-title {
                font-size: 2.05rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _tags(items: list[str], css_class: str = "tag") -> str:
    return "".join(f'<span class="{css_class}">{_escape(item)}</span>' for item in items)


def _strip_markdown(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*[-*+]\s*", "", text, flags=re.M)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\n{2,}", "。", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" 。\n\t")


def _extract_markdown_section(text: str, heading: str) -> str:
    pattern = rf"##\s*{re.escape(heading)}\s*(.*?)(?=\n##\s+|\Z)"
    match = re.search(pattern, text or "", flags=re.S)
    if not match:
        return ""
    return _strip_markdown(match.group(1))


def _split_sentences(text: str) -> list[str]:
    pieces = re.split(r"(?<=[。！？!?])\s*", text or "")
    return [piece.strip() for piece in pieces if piece.strip()]


def _ensure_sentence(text: str) -> str:
    text = (text or "").strip(" ，,。")
    if not text:
        return ""
    if text[-1] not in "。！？!?":
        text += "。"
    return text


def _section(title: str, caption: str = "") -> None:
    st.markdown(f'<div class="section-heading">{_escape(title)}</div>', unsafe_allow_html=True)
    if caption:
        st.markdown(f'<div class="section-caption">{_escape(caption)}</div>', unsafe_allow_html=True)


def _metric_card(icon: str, label: str, value: str, note: str = "") -> None:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-icon">{_escape(icon)}</div>
            <div class="metric-label">{_escape(label)}</div>
            <div class="metric-value">{_escape(value)}</div>
            <div class="metric-note">{_escape(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _status_card(label: str, value: str, accent: str = "🟢") -> None:
    st.markdown(
        f"""
        <div class="status-card">
            <div class="status-label">{_escape(label)}</div>
            <div class="status-value">{_escape(accent)} {_escape(value)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_hero() -> None:
    stack_tags = ["LangGraph", "DeepSeek", "Chroma RAG", "SQLite", "Streamlit", "Function Calling"]
    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-kicker">CS599 Agentic AI Native Project</div>
            <div class="hero-title">WeekendTripAgent</div>
            <div class="hero-subtitle">面向学生群体的国内周末短途旅行规划智能体</div>
            <div class="hero-copy">
                输入出发地、预算、天数和旅行偏好，系统将自动完成偏好提取、知识检索、
                预算校验、路线估算、冲突检查和行程生成。
            </div>
            <div>{_tags(stack_tags)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_status_bar(user_id: str) -> None:
    llm_value = "真实 DeepSeek" if not config.MOCK_MODE else "Mock 模式"
    cols = st.columns(4)
    with cols[0]:
        _status_card("LLM", llm_value, "🟢" if not config.MOCK_MODE else "🟡")
    with cols[1]:
        _status_card("RAG", "Chroma 本地知识库", "🟢")
    with cols[2]:
        _status_card("用户", user_id, "👤")
    with cols[3]:
        _status_card("工作流", "LangGraph Agent", "🧠")


def _system_health(user_id: str) -> dict:
    knowledge_dir = Path(config.TRAVEL_KNOWLEDGE_DIR)
    doc_count = len(list(knowledge_dir.glob("*.md"))) if knowledge_dir.exists() else 0
    chroma_dir = Path(config.CHROMA_DIR)
    if (chroma_dir / "chroma.sqlite3").exists():
        index_status = "已加载"
    elif (chroma_dir / "KEYWORD_FALLBACK.txt").exists():
        index_status = "使用关键词兜底"
    else:
        index_status = "未构建"
    try:
        init_db()
        sqlite_status = "已连接 / 初始化完成"
        history_count = len(list_trip_history(user_id).get("history", []))
    except Exception:
        sqlite_status = "连接失败"
        history_count = 0
    return {
        "llm_mode": "真实 DeepSeek" if not config.MOCK_MODE else "Mock",
        "rag_doc_count": doc_count,
        "rag_index_status": index_status,
        "sqlite_status": sqlite_status,
        "history_count": history_count,
        "user_id": user_id,
        "workflow": "LangGraph",
    }


def _render_system_health(user_id: str) -> None:
    _section("系统状态", "健康检查用于展示 Demo 运行环境、RAG 索引和记忆组件状态。")
    health = _system_health(user_id)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("LLM 模式", health["llm_mode"])
    c2.metric("RAG 文档数量", f"{health['rag_doc_count']} 篇")
    c3.metric("RAG 索引状态", health["rag_index_status"])
    c4.metric("SQLite 状态", health["sqlite_status"])
    c5, c6, c7 = st.columns(3)
    c5.metric("历史行程数量", f"{health['history_count']} 条")
    c6.metric("当前用户 ID", health["user_id"])
    c7.metric("Agent 工作流", health["workflow"])


def _render_system_health_cards(user_id: str) -> None:
    health = _system_health(user_id)
    rows = [
        ("LLM 模式", health["llm_mode"], "🟢" if health["llm_mode"] == "真实 DeepSeek" else "🟡"),
        ("RAG 文档数量", f"{health['rag_doc_count']} 篇", "📚"),
        ("RAG 索引状态", health["rag_index_status"], "🔎"),
        ("SQLite 状态", health["sqlite_status"], "🗄️"),
        ("历史行程数量", f"{health['history_count']} 条", "🧾"),
        ("当前用户 ID", health["user_id"], "👤"),
        ("Agent 工作流", health["workflow"], "🧠"),
    ]
    cards = []
    for label, value, icon in rows:
        cards.append(
            '<div class="health-card">'
            f'<div class="health-badge">{_escape(icon)} { _escape(label) }</div>'
            f'<div class="health-value">{_escape(value)}</div>'
            '</div>'
        )
    st.markdown(
        '<div class="health-dialog-copy">'
        '健康检查用于展示 Demo 运行环境、RAG 索引、SQLite 记忆组件和当前用户上下文。'
        '</div>'
        f'<div class="health-grid">{"".join(cards)}</div>',
        unsafe_allow_html=True,
    )


if hasattr(st, "dialog"):

    @st.dialog("系统状态 / 健康检查", width="large")
    def _open_system_health_dialog(user_id: str) -> None:
        _render_system_health_cards(user_id)

else:

    def _open_system_health_dialog(user_id: str) -> None:
        st.warning("当前 Streamlit 版本不支持弹窗展示，已在页面内显示系统状态。")
        _render_system_health_cards(user_id)


def _render_input_area(user_id: str) -> None:
    _section("旅行需求输入", "选择一个示例或直接描述你的周末短途旅行需求。")
    st.markdown('<div class="input-card">', unsafe_allow_html=True)
    cols = st.columns(5)
    for idx, example in enumerate(EXAMPLES):
        if cols[idx].button(f"示例 {idx + 1}", use_container_width=True):
            st.session_state.user_input = example
    user_input = st.text_area("旅行需求", key="user_input", height=132)
    run_clicked = st.button("🚀 生成旅行方案", type="primary", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

    if run_clicked:
        with st.spinner("Agent 正在执行 LangGraph 工作流..."):
            st.session_state.last_result = run_agent(user_input, user_id=user_id)


def _workflow_status(result: dict | None, index: int) -> tuple[str, str]:
    if not result:
        return "waiting", "等待"
    logs = "\n".join(result.get("logs", []))
    if result.get("errors") and index in [2, 3]:
        return "fallback", "兜底执行"
    if index == 2 and "关键词兜底" in logs:
        return "fallback", "兜底执行"
    if index == 3 and "mock" in logs.lower():
        return "fallback", "兜底执行"
    return "done", "已完成"


def _render_workflow(result: dict | None) -> None:
    _section("Agent 执行流程", "展示 LangGraph 多步骤任务编排，突出 Agentic AI 的工具调用链路。")
    first_row = st.columns(4)
    second_row = st.columns(4)
    for idx, (title, desc) in enumerate(WORKFLOW_STEPS, start=1):
        css_state, label = _workflow_status(result, idx)
        target = first_row[idx - 1] if idx <= 4 else second_row[idx - 5]
        with target:
            st.markdown(
                f"""
                <div class="workflow-step {css_state}">
                    <div class="workflow-index">{idx}</div>
                    <div class="workflow-title">{_escape(title)}</div>
                    <div class="workflow-desc">{_escape(desc)}</div>
                    <span class="workflow-status {css_state}">{_escape(label)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )


def _recommendation_score(result: dict) -> float:
    budget = result.get("budget_result", {})
    conflict = result.get("conflict_result", {})
    rag_count = len(result.get("rag_results", {}).get("sources", []))
    score = 4.2
    if budget.get("within_budget"):
        score += 0.25
    if not conflict.get("has_conflict"):
        score += 0.25
    if rag_count >= 3:
        score += 0.15
    return round(min(score, 5.0), 1)


def _render_overview(result: dict) -> None:
    _section("方案概览", "关键指标用于快速判断本次 Agent 规划是否可行。")
    plan = result.get("draft_plan", {})
    budget = result.get("budget_result", {})
    route = result.get("route_result", {})
    conflict = result.get("conflict_result", {})
    rag_count = len(result.get("rag_results", {}).get("sources", []))
    budget_status = "预算内" if budget.get("within_budget") else "可能超预算"
    conflict_status = "无明显冲突" if not conflict.get("has_conflict") else "需要调整"
    cols = st.columns(6)
    with cols[0]:
        _metric_card("📍", "推荐目的地", plan.get("destination", "unknown"), "基于偏好与 RAG")
    with cols[1]:
        _metric_card("💰", "预算状态", budget_status, f"预计 {budget.get('estimated_total', 0)} 元")
    with cols[2]:
        _metric_card("🚄", "交通时间", f"{route.get('duration_minutes', 0)} 分钟", route.get("transport_type", "公共交通"))
    with cols[3]:
        _metric_card("⚠️", "冲突检查", conflict_status, "节奏、预算、雨天备选")
    with cols[4]:
        _metric_card("📚", "RAG 来源", f"{rag_count} 个文档", result.get("rag_results", {}).get("embedding_provider", "embedding"))
    with cols[5]:
        _metric_card("⭐", "推荐指数", f"{_recommendation_score(result)} / 5", "课程 Demo 估算")


def _render_preferences(preferences: dict) -> None:
    _section("结构化偏好", "Agent 从自然语言中抽取出的可计算旅行需求。")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("出发地", preferences.get("departure", "unknown"))
    c2.metric("天数", f"{preferences.get('days', 2)} 天")
    c3.metric("预算", f"{preferences.get('budget', 0)} 元")
    c4.metric("同行人", preferences.get("companions", "朋友"))
    c5.metric("节奏", preferences.get("pace", "适中"))
    st.markdown("**风格标签**")
    st.markdown(_tags(_as_list(preferences.get("style_tags"))), unsafe_allow_html=True)
    constraints = _as_list(preferences.get("constraints"))
    if constraints:
        st.markdown("**其他限制**")
        st.markdown(_tags(constraints, "tag orange"), unsafe_allow_html=True)


def _destination_reason(result: dict) -> str:
    plan = result.get("draft_plan", {})
    preferences = result.get("preferences", {})
    sources = result.get("rag_results", {}).get("sources", [])
    tags = "、".join(_as_list(preferences.get("style_tags"))) or "短途旅行"
    if sources:
        return f"结合用户偏好“{tags}”与知识库来源“{sources[0]}”，该目的地更适合周末短途演示。"
    return f"结合用户偏好“{tags}”和预算约束，{plan.get('destination', '该城市')} 适合生成稳定的课程 Demo 行程。"


def _core_recommendation(result: dict) -> str:
    plan = result.get("draft_plan", {})
    preferences = result.get("preferences", {})
    budget = result.get("budget_result", {})
    route = result.get("route_result", {})
    rag_text = "\n".join(item.get("content", "") for item in result.get("rag_results", {}).get("results", []))
    base_text = _extract_markdown_section(rag_text, "核心推荐")
    sentences = [_ensure_sentence(sentence) for sentence in _split_sentences(base_text)]
    sentences = [sentence for sentence in sentences if sentence]

    destination = plan.get("destination", "目的地")
    departure = plan.get("departure", preferences.get("departure", "出发地"))
    tags = "、".join(_as_list(preferences.get("style_tags"))) or "轻松短途"
    activities = []
    for day in plan.get("itinerary", []):
        for item in day.get("activities", []):
            if isinstance(item, dict) and item.get("name"):
                activities.append(item["name"])
    activity_text = "、".join(dict.fromkeys(activities[:4])) or "核心街区和低强度景点"

    supplements = [
        f"本次推荐以{destination}为核心，围绕“{tags}”组织行程，避免把两天周末安排得过满。",
        f"行程优先串联{activity_text}，让交通、餐饮和拍照点尽量集中在可步行或公共交通可达的区域。",
        f"预算工具估算总花费约{budget.get('estimated_total', 0)}元，路线工具估算{departure}到{destination}约{route.get('duration_minutes', 0)}分钟，整体适合学生周末 Demo 展示。",
        "如果当天遇到排队、天气变化或体力不足，可以优先保留核心体验，把次要活动作为弹性备选。",
    ]
    for sentence in supplements:
        if len(sentences) >= 4:
            break
        sentences.append(_ensure_sentence(sentence))
    return " ".join(sentences[:4])


def _render_destination_detail(result: dict) -> None:
    _section("推荐目的地", "目的地推荐理由与适配说明。")
    plan = result.get("draft_plan", {})
    preferences = result.get("preferences", {})
    rag_results = result.get("rag_results", {})
    tags = _as_list(plan.get("style_tags")) or _as_list(preferences.get("style_tags"))
    notes = plan.get("reminders", [])
    source_name = rag_results.get("sources", ["旅游知识库"])[0] if rag_results.get("sources") else "旅游知识库"
    people = preferences.get("companions", "学生/朋友")
    core_recommendation = _core_recommendation(result)
    st.markdown(
        f"""
        <div class="destination-grid">
            <div class="card">
                <div class="destination-title">{_escape(plan.get("destination", "unknown"))}</div>
                <div style="color:#64748B;line-height:1.7;">{_escape(_destination_reason(result))}</div>
                <div style="margin-top:.75rem;">{_tags(tags)}</div>
                <div class="core-box">
                    <div class="core-title">核心推荐</div>
                    <div class="core-text">{_escape(core_recommendation)}</div>
                </div>
            </div>
            <div class="card">
                <div class="status-label">适合人群</div>
                <div style="font-weight:780;color:#0F172A;margin-bottom:.6rem;">{_escape(people)}</div>
                <div class="status-label">推荐天数</div>
                <div style="font-weight:780;color:#0F172A;margin-bottom:.6rem;">{_escape(plan.get("days", preferences.get("days", 2)))} 天</div>
                <div class="status-label">注意事项</div>
                <div style="color:#64748B;line-height:1.55;">{_escape(notes[0] if notes else "本项目数据为课程模拟数据，出行前请核验实时信息。")}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if source_name:
        st.markdown(
            f'<div class="knowledge-hint">知识库提示：本模块参考了 {_escape(source_name)}，完整检索片段请查看下方“本次引用知识库”。</div>',
            unsafe_allow_html=True,
        )


def _timeline_items(day: dict, is_last_day: bool) -> list[dict]:
    activities = [item for item in day.get("activities", []) if isinstance(item, dict)]
    times = ["09:00", "11:00", "14:00", "18:00"]
    items = [
        {
            "time": times[0],
            "place": "早餐 / 出发",
            "duration": "约 1 小时",
            "notes": "确认交通、天气和当天预约情况。",
        }
    ]
    for idx, activity in enumerate(activities[:3], start=1):
        items.append(
            {
                "time": times[min(idx, len(times) - 1)],
                "place": activity.get("name", "活动"),
                "duration": f"约 {activity.get('suggested_duration_hours', '?')} 小时",
                "notes": activity.get("notes", "根据现场情况灵活调整。"),
            }
        )
    items.append(
        {
            "time": "15:30" if is_last_day else "19:00",
            "place": "返回" if is_last_day else "晚餐 / 夜游",
            "duration": "约 1-2 小时",
            "notes": "预留休息和机动时间，避免行程过满。",
        }
    )
    return items


def _render_itinerary_timeline(plan: dict) -> None:
    _section("每日行程", "Timeline 展示让路线、活动与节奏更容易被老师看懂。")
    itinerary = plan.get("itinerary", [])
    if not itinerary:
        st.info("暂无结构化行程，已保留原始 Agent 输出。")
        st.markdown(plan.get("raw_text", ""))
        return
    for idx, day in enumerate(itinerary, start=1):
        items = _timeline_items(day, is_last_day=idx == len(itinerary))
        timeline_html = []
        for item in items:
            timeline_html.append(
                '<div class="timeline-item">'
                f'<div class="timeline-time">{_escape(item["time"])}</div>'
                '<div class="timeline-content">'
                f'<div class="timeline-place">{_escape(item["place"])}</div>'
                f'<div class="timeline-meta">{_escape(item["duration"])} · {_escape(item["notes"])}</div>'
                '</div>'
                '</div>'
            )
        st.markdown(
            '<div class="timeline-day">'
            f'<div class="timeline-day-title">Day {idx} · {_escape(day.get("theme", "主题体验"))}</div>'
            f'{"".join(timeline_html)}'
            '</div>',
            unsafe_allow_html=True,
        )


def _render_tool_results(result: dict) -> None:
    _section("工具调用结果", "预算、路线与冲突检查是 Function Calling / Tool Use 的核心证据。")
    budget = result.get("budget_result", {})
    route = result.get("route_result", {})
    conflict = result.get("conflict_result", {})
    c1, c2, c3 = st.columns(3)
    with c1:
        breakdown = budget.get("breakdown", {})
        rows = "".join(f"<li>{_escape(k)}：{_escape(v)} 元</li>" for k, v in breakdown.items())
        st.markdown(
            f"""
            <div class="tool-card">
                <div class="tool-title">💰 预算估算</div>
                <div>总预算：<b>{_escape(budget.get("budget", 0))} 元</b></div>
                <div>预计花费：<b>{_escape(budget.get("estimated_total", 0))} 元</b></div>
                <div>状态：<b style="color:{'#16A34A' if budget.get("within_budget") else '#EF4444'};">
                    {_escape("预算内" if budget.get("within_budget") else "超预算")}
                </b></div>
                <ul style="color:#64748B;line-height:1.65;margin-top:.45rem;">{rows}</ul>
                <div style="color:#64748B;font-size:.86rem;">{_escape(budget.get("suggestion", ""))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="tool-card">
                <div class="tool-title">🚄 路线估算</div>
                <div>出发地：<b>{_escape(route.get("from", "unknown"))}</b></div>
                <div>目的地：<b>{_escape(route.get("to", "unknown"))}</b></div>
                <div>交通方式：<b>{_escape(route.get("transport_type", "公共交通"))}</b></div>
                <div>预计时间：<b>{_escape(route.get("duration_minutes", 0))} 分钟</b></div>
                <div>预计费用：<b>{_escape(route.get("estimated_cost", 0))} 元</b></div>
                <div style="color:#64748B;font-size:.86rem;margin-top:.6rem;">{_escape(route.get("notes", ""))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        issues = conflict.get("issues", [])
        suggestions = conflict.get("suggestions", [])
        issue_rows = "".join(f"<li>{_escape(item)}</li>" for item in issues) or "<li>无明显冲突</li>"
        suggestion_rows = "".join(f"<li>{_escape(item)}</li>" for item in suggestions) or "<li>保持当前节奏并预留机动时间</li>"
        st.markdown(
            f"""
            <div class="tool-card">
                <div class="tool-title">⚠️ 冲突检查</div>
                <div>是否存在冲突：
                    <b style="color:{'#EF4444' if conflict.get("has_conflict") else '#16A34A'};">
                        {_escape("存在" if conflict.get("has_conflict") else "不存在")}
                    </b>
                </div>
                <div style="margin-top:.55rem;color:#0F172A;font-weight:750;">问题列表</div>
                <ul style="color:#64748B;line-height:1.65;">{issue_rows}</ul>
                <div style="color:#0F172A;font-weight:750;">优化建议</div>
                <ul style="color:#64748B;line-height:1.65;">{suggestion_rows}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_rag_sources(result: dict, show_snippets: bool) -> None:
    _section("本次引用知识库", "展示 RAG 命中的文档、相似度与检索片段，是课程评分重点。")
    rag_results = result.get("rag_results", {})
    sources = rag_results.get("results", [])
    if not sources:
        st.info("未命中高相关 RAG 文档，本次方案主要由规则兜底生成。")
        return
    st.caption(f"检索模式：{'关键词兜底' if rag_results.get('fallback_used') else rag_results.get('embedding_provider', 'embedding')}")
    for item in sources:
        match_label = item.get("match_type") or ("关键词命中" if rag_results.get("fallback_used") else "向量相似度")
        score = item.get("score", "-")
        title = f"{item.get('source', 'unknown')} · {match_label}：{score}"
        with st.expander(title, expanded=show_snippets):
            meta_cols = st.columns(4)
            meta_cols[0].metric("文档类型", item.get("doc_type", "unknown"))
            meta_cols[1].metric("小节", item.get("section", "全文"))
            meta_cols[2].metric("城市", item.get("city", "unknown"))
            meta_cols[3].metric("作用", item.get("role", "用于补充旅行规则"))
            tags = _as_list(item.get("tags"))
            if tags:
                st.markdown(_tags(tags), unsafe_allow_html=True)
            st.write(_strip_markdown(item.get("content", ""))[:220])


def _render_logs(result: dict, show_logs: bool) -> None:
    _section("Agent 执行日志", "用于展示 Agent 可观测性与每个节点的执行记录。")
    logs = result.get("logs", [])
    if not logs:
        st.caption("暂无日志。")
        return
    log_lines = []
    for idx, log in enumerate(logs, start=1):
        log_lines.append(f"[log-{idx:02d}] {_escape(log)}")
    log_html = "<br/>".join(log_lines)
    with st.expander("查看 Agent 执行日志", expanded=show_logs):
        st.markdown(f'<div class="log-box">{log_html}</div>', unsafe_allow_html=True)
    if result.get("errors"):
        st.error("错误记录：" + " | ".join(result.get("errors", [])))


def _render_history(user_id: str) -> None:
    with st.expander("历史行程", expanded=False):
        history = list_trip_history(user_id).get("history", [])
        if not history:
            st.caption("暂无历史行程。")
            return
        for item in history[:5]:
            st.write(f"- {item.get('title')} · {item.get('created_at')}")


def _render_sidebar() -> tuple[str, bool, bool]:
    with st.sidebar:
        st.subheader("设置")
        user_id = st.text_input("用户 ID", value="demo_user")
        show_logs = st.checkbox("显示 Agent 日志", value=True)
        show_rag_snippets = st.checkbox("展开 RAG 片段", value=False)
        if st.button("清空当前结果", use_container_width=True):
            st.session_state.pop("last_result", None)
        if st.button("查看系统状态", use_container_width=True):
            _open_system_health_dialog(user_id)
        st.divider()
        _render_history(user_id)
    return user_id, show_logs, show_rag_snippets


def main() -> None:
    st.set_page_config(page_title="WeekendTripAgent", layout="wide")
    _inject_style()

    if "user_input" not in st.session_state:
        st.session_state.user_input = EXAMPLES[0]

    user_id, show_logs, show_rag_snippets = _render_sidebar()
    _render_hero()
    _render_status_bar(user_id)
    _render_input_area(user_id)

    result = st.session_state.get("last_result")
    _render_workflow(result)

    if result:
        _render_overview(result)
        _render_preferences(result.get("preferences", {}))
        _render_destination_detail(result)
        _render_itinerary_timeline(result.get("draft_plan", {}))
        _render_tool_results(result)
        _render_rag_sources(result, show_rag_snippets)
        _render_logs(result, show_logs)
        _section("历史行程", "SQLite 记忆机制保存当前用户最近生成的旅行方案。")
        _render_history(user_id)
        with st.expander("结构化 Agent 状态（调试）", expanded=False):
            st.json(result)


if __name__ == "__main__":
    main()
