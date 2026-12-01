from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from agent.state import AgentState
from agent.prompts import get_system_prompt_for_role
from guardrails.input_guardrails import validate_user_input
from guardrails.output_guardrails import sanitize_agent_output

def guardrail_node(state: AgentState) -> dict:
    """
    Nút 1: Input Guardrail Node
    Kiểm tra bảo mật, phát hiện Prompt Injection và che giấu PII
    trước khi cho phép câu hỏi đi vào mô hình LLM.
    """
    messages = state["messages"]
    last_user_msg = messages[-1].content if messages else ""

    is_valid, result = validate_user_input(last_user_msg)
    
    if not is_valid:
        return {
            "is_blocked": True,
            "block_reason": result
        }
    
    # Bọc dữ liệu sạch bằng Delimiter chống injection
    safe_user_content = f"<USER_QUERY>\n{result}\n</USER_QUERY>"
    # Truyền đúng id của tin nhắn gốc để add_messages ghi đè in-place (xóa hoàn toàn PII thô khỏi state)
    last_msg_id = messages[-1].id if messages else None
    sanitized_msg = HumanMessage(id=last_msg_id, content=safe_user_content)

    return {
        "messages": [sanitized_msg],
        "is_blocked": False,
        "block_reason": None
    }

def blocked_response_node(state: AgentState) -> dict:
    """
    Nút 2: Blocked Response Node
    Khi người dùng vi phạm Guardrail (hỏi về hack, chính trị, injection),
    nút này sẽ ngay lập tức trả lời từ chối mà KHÔNG CẦN TỐN TOKEN gọi LLM!
    """
    reason = state.get("block_reason") or "Yêu cầu không hợp lệ."
    return {
        "messages": [AIMessage(content=reason)]
    }

def create_model_node(llm, tools):
    """
    Nút 3: Model Node
    Gọi mô hình LLM đã được bind với danh sách Tools cho phép.
    """
    llm_with_tools = llm.bind_tools(tools)
    
    def model_node(state: AgentState) -> dict:
        role = state.get("user_role", "guest")
        system_prompt = get_system_prompt_for_role(role)
        
        # Ghép System Prompt vào đầu danh sách messages
        full_messages = [SystemMessage(content=system_prompt)] + list(state["messages"])
        response = llm_with_tools.invoke(full_messages)
        
        # Thu thập danh sách tool được gọi nếu có
        tools_called = []
        if getattr(response, "tool_calls", None):
            for tc in response.tool_calls:
                tools_called.append(tc.get("name"))
        else:
            # Chạy qua Output Guardrail làm sạch câu trả lời cuối cùng
            response.content = sanitize_agent_output(response.content)

        return {
            "messages": [response],
            "tools_called": tools_called
        }

    return model_node
