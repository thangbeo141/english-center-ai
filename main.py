import json
from typing import Optional
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

from core.config import settings
from core.memory_store import (
    load_user_memories,
    clear_user_memories,
    delete_single_memory,
    save_memory_background,
)
from agent.graph import create_nextstep_agent
from guardrails.input_guardrails import mask_pii

# Khởi tạo bộ giới hạn tốc độ (Rate Limiter) chống spam API
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Production-Grade RAG-based AI Agent Service using LangGraph & Multi-layered Guardrails for NextStep English Center",
    version=settings.VERSION
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Cấu hình CORS để Frontend/Backend Node.js gọi sang không bị chặn
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_llm_instance = None


def get_llm():
    global _llm_instance
    if _llm_instance is None:
        if not settings.OPENROUTER_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="Chưa cấu hình OPENROUTER_API_KEY trong file .env của english-center-ai!"
            )

        _llm_instance = ChatOpenAI(
            model=settings.OPENROUTER_MODEL,
            openai_api_key=settings.OPENROUTER_API_KEY,
            openai_api_base=settings.OPENROUTER_BASE_URL,
            default_headers={
                "HTTP-Referer": "http://localhost:8000",
                "X-Title": "English Center AI Agent"
            },
            temperature=0.0,
            max_tokens=800
        )
    return _llm_instance

class HistoryItem(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    user_role: Optional[str] = "guest" # "guest", "student", "teacher", "admin"
    user_id: Optional[int] = None
    history: Optional[list[HistoryItem]] = []

@app.get("/")
def read_root():
    return {
        "status": "online",
        "service": "english-center-ai",
        "version": settings.VERSION,
        "features": [
            "LangGraph StateGraph Engine",
            "Neon PostgreSQL Connection Pool (Threaded)",
            "pgvector 0.8.7 Cosine Semantic Search",
            "Input Guardrail (Prompt Injection / PII Masking)",
            "Output Guardrail (Data Leak Protection)",
            "TTLCache (10-minute caching for course data)",
            "SlowAPI Rate Limiter (60 req/min)",
            "Internal Service Security Gate"
        ],
        "message": "AI Agent Service is fully optimized and ready!"
    }

@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.post("/api/chat/agent")
@limiter.limit("60/minute") # Giới hạn tối đa 60 câu hỏi/phút trên mỗi địa chỉ IP
def chat_with_agent(
    request: Request,
    payload: ChatRequest,
    background_tasks: BackgroundTasks,
    x_internal_api_key: Optional[str] = Header(None, alias="X-Internal-API-Key")
):
    """
    API Chat chính thức sử dụng Đồ thị LangGraph StateGraph đa tầng:
    - Bảo vệ cổng bằng Rate Limiting (60 requests/phút).
    - Hỗ trợ xác thực Internal API Key khi gọi từ Backend Node.js.
    - Đi qua Node Input Guardrail (chống Prompt Injection, lọc chủ đề cấm, che giấu PII).
    - Tra cứu dữ liệu có kèm Connection Pool và In-Memory TTLCache.
    """
    # Kiểm tra Internal API Key nếu có cấu hình bắt buộc
    if settings.INTERNAL_API_KEY and x_internal_api_key:
        if x_internal_api_key != settings.INTERNAL_API_KEY:
            raise HTTPException(status_code=403, detail="X-Internal-API-Key không hợp lệ!")

    try:
        llm = get_llm()
        role = payload.user_role or "guest"
        agent_graph = create_nextstep_agent(llm, role=role, user_id=payload.user_id)
        
        # Khởi tạo State đầu vào cho Đồ thị LangGraph (kèm lịch sử hội thoại ngắn hạn tối đa 6 lượt gần nhất)
        history_messages = []
        for item in (payload.history or [])[-6:]:
            text = (item.content or "").strip()
            if not text:
                continue
            if item.role == "user":
                history_messages.append(HumanMessage(content=mask_pii(text[:500])))
            elif item.role == "assistant":
                history_messages.append(AIMessage(content=text[:1200]))

        initial_state = {
            "messages": history_messages + [HumanMessage(content=payload.message)],
            "user_role": role,
            "user_id": payload.user_id,
            "user_memories": [],
            "is_blocked": False,
            "block_reason": None,
            "tools_called": []
        }
        
        # Chạy Đồ thị
        final_state = agent_graph.invoke(initial_state)
        
        messages = final_state.get("messages", [])
        is_blocked = final_state.get("is_blocked", False)
        tools_used = final_state.get("tools_called", [])
        
        final_answer = ""
        pending_action = None

        for msg in reversed(messages):
            if not final_answer and isinstance(msg, AIMessage) and msg.content:
                final_answer = msg.content
            if pending_action is None and isinstance(msg, ToolMessage) and getattr(msg, "name", "") == "prepare_course_enrollment":
                try:
                    tool_data = json.loads(msg.content)
                    if tool_data.get("status") in ("CONFIRMATION_REQUIRED", "AUTH_REQUIRED"):
                        pending_action = {
                            "type": tool_data.get("action_type"),
                            "course_id": tool_data.get("course_id"),
                            "course_title": tool_data.get("course_title"),
                            "price": tool_data.get("price"),
                        }
                except Exception:
                    pass

        # Đẩy trích xuất & lưu Long-term Memory ra chạy nền sau khi đã chuẩn bị xong câu trả lời
        if background_tasks is not None and not is_blocked and role != "guest" and payload.user_id:
            last_human = ""
            for msg in reversed(messages):
                if isinstance(msg, HumanMessage):
                    last_human = msg.content
                    break
            if last_human:
                background_tasks.add_task(save_memory_background, llm, payload.user_id, last_human)

        return {
            "success": True,
            "user_message": payload.message,
            "user_role": role,
            "is_blocked": is_blocked,
            "ai_response": final_answer,
            "pending_action": pending_action,
            "memories_count": len(final_state.get("user_memories") or []),
            "tools_used": list(set(tools_used)),
            "total_graph_messages": len(messages),
            "model_used": settings.OPENROUTER_MODEL
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi thực thi LangGraph Agent: {str(e)}")


def _require_internal_key(x_internal_api_key: Optional[str]):
    if settings.INTERNAL_API_KEY and x_internal_api_key != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=403, detail="X-Internal-API-Key không hợp lệ hoặc bị thiếu!")


@app.get("/api/memory/{user_id}")
def get_memories_endpoint(
    user_id: int,
    x_internal_api_key: Optional[str] = Header(None, alias="X-Internal-API-Key"),
):
    _require_internal_key(x_internal_api_key)
    memories = load_user_memories(user_id)
    return {"success": True, "user_id": user_id, "memories": memories}


@app.delete("/api/memory/{user_id}")
def delete_all_memories_endpoint(
    user_id: int,
    x_internal_api_key: Optional[str] = Header(None, alias="X-Internal-API-Key"),
):
    """Right to be Forgotten (Slide 22): Xóa toàn bộ trí nhớ dài hạn của user_id."""
    _require_internal_key(x_internal_api_key)
    deleted_count = clear_user_memories(user_id)
    return {"success": True, "user_id": user_id, "deleted_count": deleted_count}


@app.delete("/api/memory/{user_id}/{memory_key}")
def delete_one_memory_endpoint(
    user_id: int,
    memory_key: str,
    x_internal_api_key: Optional[str] = Header(None, alias="X-Internal-API-Key"),
):
    _require_internal_key(x_internal_api_key)
    deleted = delete_single_memory(user_id, memory_key)
    return {"success": True, "user_id": user_id, "memory_key": memory_key, "deleted": deleted}
