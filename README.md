# NextStep English Center — AI Microservice (`english-center-ai`)

FastAPI + LangGraph AI Agent service featuring Hybrid GraphRAG (`pgvector` + Jina Cloud Reranker + `NetworkX` Knowledge Graph) and multi-layered Input/Output Guardrails.

## Architecture
- **LangGraph StateGraph:** `input_guardrail` -> (`blocked_response` | `model_node` <-> `tools_node`)
- **Database Tool:** `get_available_courses` (Neon PostgreSQL + `TTLCache`)
- **Hybrid GraphRAG Tool:** `search_center_policy` (`pgvector` Top-8 -> Jina Rerank Top-3 -> `NetworkX` 2-hop Knowledge Graph)
- **Guardrails:** Prompt Injection blocking, Off-topic filtering, PII masking (phone/email), Output secret scrubbing, SlowAPI rate limiting.

## Local Setup
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Render Deployment
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables:** Copy keys from `.env.example` into Render Dashboard.
