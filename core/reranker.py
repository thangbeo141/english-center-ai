import logging
import tempfile
from pathlib import Path
import requests
from core.config import settings

logger = logging.getLogger(__name__)


class CloudReranker:
    """
    Reranker siêu nhẹ tối ưu cho Cloud Deployment (Render 512MB RAM / Vercel):
    1. Nếu có COHERE_API_KEY -> gọi Cohere Rerank API (rerank-v3.5).
    2. Nếu có JINA_API_KEY -> gọi Jina Rerank API (jina-reranker-v2-base-multilingual).
    3. Fallback -> dùng FlashRank (ONNX 3MB trên CPU) để hệ thống luôn hoạt động dù chưa cấu hình key.
    """

    def __init__(self):
        self._flashrank_ranker = None

    def _get_flashrank(self):
        if self._flashrank_ranker is None:
            from flashrank import Ranker
            cache_dir = Path(tempfile.gettempdir()) / "flashrank_cache"
            self._flashrank_ranker = Ranker(
                model_name="ms-marco-TinyBERT-L-2-v2",
                cache_dir=str(cache_dir),
            )
        return self._flashrank_ranker

    def _rerank_via_api(
        self, url: str, api_key: str, model: str, query: str, documents: list[dict], top_k: int
    ) -> list[dict]:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "query": query,
            "top_n": top_k,
            "documents": [doc["content"] for doc in documents],
        }
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        data = response.json()

        scored_docs = []
        for item in data.get("results", []):
            idx = item["index"]
            doc_copy = dict(documents[idx])
            doc_copy["rerank_score"] = float(item.get("relevance_score", 0.0))
            scored_docs.append(doc_copy)

        scored_docs.sort(key=lambda x: x["rerank_score"], reverse=True)
        return scored_docs[:top_k]

    def _rerank_via_flashrank(self, query: str, documents: list[dict], top_k: int) -> list[dict]:
        from flashrank import RerankRequest
        ranker = self._get_flashrank()
        passages = [{"id": str(i), "text": doc["content"]} for i, doc in enumerate(documents)]
        results = ranker.rerank(RerankRequest(query=query, passages=passages))

        scored_docs = []
        for res in results[:top_k]:
            idx = int(res["id"])
            doc_copy = dict(documents[idx])
            doc_copy["rerank_score"] = float(res["score"])
            scored_docs.append(doc_copy)
        return scored_docs

    def rerank(self, query: str, documents: list[dict], top_k: int = 3) -> list[dict]:
        if not documents:
            return []

        if settings.COHERE_API_KEY:
            try:
                return self._rerank_via_api(
                    url="https://api.cohere.com/v2/rerank",
                    api_key=settings.COHERE_API_KEY,
                    model="rerank-v3.5",
                    query=query,
                    documents=documents,
                    top_k=top_k,
                )
            except Exception as e:
                logger.warning(f"Cohere Rerank API lỗi ({e}), fallback sang FlashRank...")

        if settings.JINA_API_KEY:
            try:
                return self._rerank_via_api(
                    url="https://api.jina.ai/v1/rerank",
                    api_key=settings.JINA_API_KEY,
                    model="jina-reranker-v2-base-multilingual",
                    query=query,
                    documents=documents,
                    top_k=top_k,
                )
            except Exception as e:
                logger.warning(f"Jina Rerank API lỗi ({e}), fallback sang FlashRank...")

        return self._rerank_via_flashrank(query, documents, top_k)


reranker = CloudReranker()
