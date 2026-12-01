from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

from agent.state import AgentState
from agent.nodes import guardrail_node, blocked_response_node, create_model_node
from tools.course_tools import (
    get_available_courses,
    make_prepare_enrollment_tool,
    make_get_my_courses_tool,
)
from tools.policy_tools import search_center_policy

def create_nextstep_agent(llm, role: str = "guest", user_id: int | None = None):
    """
    Xây dựng Đồ thị LangGraph StateGraph hoàn chỉnh theo chuẩn kiến trúc:
    - Node 1: `input_guardrail` (Kiểm tra an toàn & Prompt Injection)
    - Node 2: `blocked_response` (Trả về cảnh báo nếu vi phạm, tiết kiệm token)
    - Node 3: `model_node` (LLM suy luận & sinh tool calls)
    - Node 4: `tools_node` (Thực thi các tool Database/RAG/HITL Enrollment)
    """
    # 1. Danh sách Tools (gắn user_role và user_id an toàn vào closure)
    prepare_enrollment_tool = make_prepare_enrollment_tool(user_role=role, user_id=user_id)
    get_my_courses_tool = make_get_my_courses_tool(user_role=role, user_id=user_id)
    tools = [prepare_enrollment_tool, get_my_courses_tool, get_available_courses, search_center_policy]
    
    # 2. Khởi tạo StateGraph với AgentState
    graph = StateGraph(AgentState)
    
    # 3. Đăng ký các Nodes vào đồ thị
    graph.add_node("input_guardrail", guardrail_node)
    graph.add_node("blocked_response", blocked_response_node)
    graph.add_node("model_node", create_model_node(llm, tools))
    graph.add_node("tools_node", ToolNode(tools))
    
    # 4. Định nghĩa các đường rẽ nhánh (Edges)
    # START -> Luôn đi vào Input Guardrail đầu tiên
    graph.add_edge(START, "input_guardrail")
    
    # Rẽ nhánh sau Guardrail: Nếu bị chặn -> blocked_response; Nếu an toàn -> model_node
    def route_after_guardrail(state: AgentState):
        if state.get("is_blocked"):
            return "blocked_response"
        return "model_node"
    
    graph.add_conditional_edges(
        "input_guardrail",
        route_after_guardrail,
        {
            "blocked_response": "blocked_response",
            "model_node": "model_node"
        }
    )
    
    # Nút blocked_response -> Kết thúc luôn
    graph.add_edge("blocked_response", END)
    
    # Rẽ nhánh sau Model: Nếu có Tool Call -> đi sang tools_node; Nếu trả lời xong -> END
    def route_after_model(state: AgentState):
        last_msg = state["messages"][-1]
        if getattr(last_msg, "tool_calls", None):
            return "tools_node"
        return END

    graph.add_conditional_edges(
        "model_node",
        route_after_model,
        {
            "tools_node": "tools_node",
            END: END
        }
    )
    
    # Sau khi chạy Tools xong -> Quay trở lại model_node để tổng hợp câu trả lời
    graph.add_edge("tools_node", "model_node")
    
    # 5. Biên dịch đồ thị (Compile)
    app = graph.compile()
    return app
