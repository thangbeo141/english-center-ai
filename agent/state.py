from typing import TypedDict, Annotated, Sequence, Optional
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    """
    Trạng thái luân chuyển xuyên suốt Đồ thị LangGraph (StateGraph):
    - messages: Lịch sử tin nhắn trao đổi (User, Assistant, Tool).
    - user_role: Vai trò của người dùng (guest, student, teacher, admin) để phân quyền Tool.
    - is_blocked: Trạng thái chặn của Input Guardrail (True nếu vi phạm).
    - block_reason: Lý do chặn nếu vi phạm Guardrail.
    - tools_called: Danh sách các công cụ đã được AI kích hoạt.
    """
    messages: Annotated[Sequence[BaseMessage], add_messages]
    user_role: str
    user_id: Optional[int]
    is_blocked: bool
    block_reason: Optional[str]
    tools_called: Annotated[list[str], lambda x, y: x + y]
