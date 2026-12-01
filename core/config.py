import os
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseModel):
    PROJECT_NAME: str = "English Center AI Service"
    VERSION: str = "2.1.0"
    PORT: int = int(os.getenv("PORT", 8000))
    
    # OpenRouter LLM Config
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_MODEL: str = os.getenv("OPENROUTER_MODEL", "google/gemini-flash-1.5")
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

    # Cloud Reranker API Config (Ưu tiên Cohere hoặc Jina, fallback FlashRank)
    COHERE_API_KEY: str = os.getenv("COHERE_API_KEY", "")
    JINA_API_KEY: str = os.getenv("JINA_API_KEY", "")
    
    # Neon PostgreSQL Config
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    
    # Internal Security Secret Key (Chỉ cho phép Backend Node.js gọi vào)
    INTERNAL_API_KEY: str = os.getenv("INTERNAL_API_KEY", "nextstep_secret_key_2026")
    
    # Cache Settings
    COURSE_CACHE_TTL: int = 600 # 10 phút

settings = Settings()
