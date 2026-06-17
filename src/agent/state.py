from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    user_input: str
    user_id: str
    preferences: dict[str, Any]
    rag_results: dict[str, Any]
    draft_plan: dict[str, Any]
    budget_result: dict[str, Any]
    route_result: dict[str, Any]
    conflict_result: dict[str, Any]
    save_result: dict[str, Any]
    final_answer: str
    logs: list[str]
    errors: list[str]


def ensure_state_defaults(state: AgentState) -> AgentState:
    state.setdefault("logs", [])
    state.setdefault("errors", [])
    state.setdefault("user_id", "demo_user")
    return state

