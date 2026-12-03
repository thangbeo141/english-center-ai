from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

from agent.state import AgentState
from agent.nodes import (
    guardrail_node,
    blocked_response_node,
    load_memory_node,
    create_model_node,
    create_save_memory_node,
)
from tools.course_tools import (
    get_available_courses,
    make_prepare_enrollment_tool,
    make_get_my_courses_tool,
)
from tools.policy_tools import search_center_policy


def create_nextstep_agent(llm, role: str = "guest", user_id: int | None = None):
    """
    Xây dựng Đồ thị LangGraph StateGraph hoàn chỉnh:
    - input_guardrail -> (blocked_response -> END) | (load_memory -> model_node <-> tools_node -> save_memory -> END)
    """
    prepare_enrollment_tool = make_prepare_enrollment_tool(user_role=role, user_id=user_id)
    get_my_courses_tool = make_get_my_courses_tool(user_role=role, user_id=user_id)
    tools = [prepare_enrollment_tool, get_my_courses_tool, get_available_courses, search_center_policy]

    graph = StateGraph(AgentState)

    graph.add_node("input_guardrail", guardrail_node)
    graph.add_node("blocked_response", blocked_response_node)
    graph.add_node("load_memory", load_memory_node)
    graph.add_node("model_node", create_model_node(llm, tools))
    graph.add_node("tools_node", ToolNode(tools))
    graph.add_node("save_memory", create_save_memory_node(llm))

    graph.add_edge(START, "input_guardrail")

    def route_after_guardrail(state: AgentState):
        if state.get("is_blocked"):
            return "blocked_response"
        return "load_memory"

    graph.add_conditional_edges(
        "input_guardrail",
        route_after_guardrail,
        {
            "blocked_response": "blocked_response",
            "load_memory": "load_memory",
        },
    )

    graph.add_edge("blocked_response", END)
    graph.add_edge("load_memory", "model_node")

    def route_after_model(state: AgentState):
        last_msg = state["messages"][-1]
        if getattr(last_msg, "tool_calls", None):
            return "tools_node"
        return "save_memory"

    graph.add_conditional_edges(
        "model_node",
        route_after_model,
        {
            "tools_node": "tools_node",
            "save_memory": "save_memory",
        },
    )

    graph.add_edge("tools_node", "model_node")
    graph.add_edge("save_memory", END)

    return graph.compile()
