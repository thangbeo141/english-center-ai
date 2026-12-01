from typing import Optional
from fastapi import FastAPI, HTTPException, Request, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage

from core.config import settings
from agent.graph import create_nextstep_agent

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

def get_llm():
    if not settings.OPENROUTER_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Chưa cấu hình OPENROUTER_API_KEY trong file .env của english-center-ai!"
        )
    
    return ChatOpenAI(
        model=settings.OPENROUTER_MODEL,
        openai_api_key=settings.OPENROUTER_API_KEY,
        openai_api_base=settings.OPENROUTER_BASE_URL,
        default_headers={
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "English Center AI Agent"
        },
        temperature=0.2
    )

class ChatRequest(BaseModel):
    message: str
    user_role: Optional[str] = "guest" # "guest", "student", "teacher", "admin"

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
        agent_graph = create_nextstep_agent(llm, role=payload.user_role)
        
        # Khởi tạo State đầu vào cho Đồ thị LangGraph
        initial_state = {
            "messages": [HumanMessage(content=payload.message)],
            "user_role": payload.user_role or "guest",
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
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content:
                final_answer = msg.content
                break

        return {
            "success": True,
            "user_message": payload.message,
            "user_role": payload.user_role or "guest",
            "is_blocked": is_blocked,
            "ai_response": final_answer,
            "tools_used": list(set(tools_used)),
            "total_graph_messages": len(messages),
            "model_used": settings.OPENROUTER_MODEL
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi thực thi LangGraph Agent: {str(e)}")
