from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from agent.state import AgentState
from agent.prompts import get_system_prompt_for_role
from guardrails.input_guardrails import validate_user_input
from guardrails.output_guardrails import sanitize_agent_output
from core.memory_store import (
    load_user_memories,
    format_memories_for_prompt,
    extract_learning_facts,
    upsert_user_memories,
)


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
            "block_reason": result,
        }

    last_msg_id = messages[-1].id if messages else None
    sanitized_msg = HumanMessage(id=last_msg_id, content=result)

    return {
        "messages": [sanitized_msg],
        "is_blocked": False,
        "block_reason": None,
    }


def blocked_response_node(state: AgentState) -> dict:
    """
    Nút 2: Blocked Response Node
    Khi người dùng vi phạm Guardrail, trả lời từ chối ngay với chi phí 0 token LLM.
    """
    reason = state.get("block_reason") or "Yêu cầu không hợp lệ."
    return {
        "messages": [AIMessage(content=reason)],
    }


def load_memory_node(state: AgentState) -> dict:
    """
    Nút 3: Load Memory Node (Slide 16)
    Nạp Long-term Memory theo user_id từ Neon PostgreSQL (0 token LLM).
    """
    user_id = state.get("user_id")
    role = state.get("user_role", "guest")
    if not user_id or role == "guest":
        return {"user_memories": []}

    memories = load_user_memories(user_id)
    return {"user_memories": memories}


def create_model_node(llm, tools):
    """
    Nút 4: Model Node
    Gọi mô hình LLM đã bind Tools kèm ngữ cảnh Long-term Memory & Role Prompt.
    """
    llm_with_tools = llm.bind_tools(tools)

    def model_node(state: AgentState) -> dict:
        role = state.get("user_role", "guest")
        memory_text = format_memories_for_prompt(state.get("user_memories") or [])
        system_prompt = get_system_prompt_for_role(role, memory_context=memory_text)

        full_messages = [SystemMessage(content=system_prompt)] + list(state["messages"])
        response = llm_with_tools.invoke(full_messages)

        tools_called = []
        if getattr(response, "tool_calls", None):
            for tc in response.tool_calls:
                tools_called.append(tc.get("name"))
        else:
            response.content = sanitize_agent_output(response.content)

        return {
            "messages": [response],
            "tools_called": tools_called,
        }

    return model_node


def create_save_memory_node(llm):
    """
    Nút 5: Save Memory Node (Slide 14 & 16)
    Chỉ trích xuất và lưu thông tin học tập sau khi lượt trả lời hoàn tất,
    và chỉ lưu cho tài khoản đã đăng nhập hợp lệ.
    """
    def save_memory_node(state: AgentState) -> dict:
        user_id = state.get("user_id")
        role = state.get("user_role", "guest")
        if not user_id or role == "guest" or state.get("is_blocked"):
            return {}

        # Lấy tin nhắn HumanMessage cuối cùng của user trong lượt hiện tại
        last_human = ""
        for msg in reversed(state.get("messages") or []):
            if isinstance(msg, HumanMessage):
                last_human = msg.content
                break

        facts = extract_learning_facts(llm, last_human)
        if facts:
            upsert_user_memories(user_id, facts, source="chat")
            updated_memories = load_user_memories(user_id)
            return {"user_memories": updated_memories}
        return {}

    return save_memory_node
