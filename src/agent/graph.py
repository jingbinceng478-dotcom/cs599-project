from src.agent.nodes import (
    budget_check_node,
    conflict_check_node,
    destination_retrieval_node,
    final_response_node,
    itinerary_plan_node,
    preference_extract_node,
    route_check_node,
    save_plan_node,
)
from src.agent.state import AgentState, ensure_state_defaults


NODE_SEQUENCE = [
    preference_extract_node,
    destination_retrieval_node,
    itinerary_plan_node,
    budget_check_node,
    route_check_node,
    conflict_check_node,
    save_plan_node,
    final_response_node,
]


def build_graph():
    try:
        from langgraph.graph import END, START, StateGraph

        graph = StateGraph(AgentState)
        graph.add_node("preference_extract_node", preference_extract_node)
        graph.add_node("destination_retrieval_node", destination_retrieval_node)
        graph.add_node("itinerary_plan_node", itinerary_plan_node)
        graph.add_node("budget_check_node", budget_check_node)
        graph.add_node("route_check_node", route_check_node)
        graph.add_node("conflict_check_node", conflict_check_node)
        graph.add_node("save_plan_node", save_plan_node)
        graph.add_node("final_response_node", final_response_node)
        graph.add_edge(START, "preference_extract_node")
        graph.add_edge("preference_extract_node", "destination_retrieval_node")
        graph.add_edge("destination_retrieval_node", "itinerary_plan_node")
        graph.add_edge("itinerary_plan_node", "budget_check_node")
        graph.add_edge("budget_check_node", "route_check_node")
        graph.add_edge("route_check_node", "conflict_check_node")
        graph.add_edge("conflict_check_node", "save_plan_node")
        graph.add_edge("save_plan_node", "final_response_node")
        graph.add_edge("final_response_node", END)
        return graph.compile()
    except Exception:
        return None


def run_agent(user_input: str, user_id: str = "demo_user") -> AgentState:
    state: AgentState = ensure_state_defaults({"user_input": user_input, "user_id": user_id})
    graph = build_graph()
    if graph is not None:
        return graph.invoke(state)
    for node in NODE_SEQUENCE:
        state = node(state)
    state["logs"].insert(0, "LangGraph 不可用，已使用顺序执行器兜底。")
    return state

