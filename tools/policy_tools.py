from cachetools import TTLCache
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from core.database import get_db_cursor
from core.config import settings
from core.reranker import reranker
from core.knowledge_graph import knowledge_graph

# Cache kết quả tra cứu chính sách (Vector + Rerank + GraphRAG) trong 10 phút
_policy_cache = TTLCache(maxsize=64, ttl=settings.COURSE_CACHE_TTL)
_embeddings_instance = None


def get_embeddings():
    global _embeddings_instance
    if _embeddings_instance is None:
        if not settings.OPENROUTER_API_KEY:
            raise ValueError("Chưa cấu hình OPENROUTER_API_KEY trong file .env!")
        _embeddings_instance = OpenAIEmbeddings(
            model="openai/text-embedding-3-small",
            openai_api_key=settings.OPENROUTER_API_KEY,
            openai_api_base=settings.OPENROUTER_BASE_URL,
        )
    return _embeddings_instance


@tool
def search_center_policy(query: str) -> str:
    """
    Tra cứu quy chế hoạt động, nội quy học tập, chính sách bảo lưu khóa học, 
    quy định hoàn trả học phí, quyền lợi học thử và cam kết chuẩn đầu ra của Trung tâm Tiếng Anh NextStep từ tài liệu PDF chính thức.
    Hãy sử dụng công cụ này bất cứ khi nào người dùng hỏi về: bảo lưu, hoàn tiền, rút học phí, nghỉ học, quy định chuyên cần, cam kết thi lại, học thử hoặc chuyển lớp.
    """
    cache_key = " ".join((query or "").strip().lower().split())
    if cache_key and cache_key in _policy_cache:
        return _policy_cache[cache_key]

    try:
        embeddings = get_embeddings()
        query_vector = embeddings.embed_query(query)

        with get_db_cursor() as cur:
            # Stage 1 (Bi-Encoder): Lấy rộng Top 8 đoạn tiềm năng nhất từ pgvector
            cur.execute("""
                SELECT 
                    id,
                    content,
                    1 - (embedding <=> %s::vector) AS similarity
                FROM policy_documents
                ORDER BY embedding <=> %s::vector ASC
                LIMIT 8;
            """, (query_vector, query_vector))
            results = cur.fetchall()

        if not results:
            return "Không tìm thấy điều khoản hoặc chính sách phù hợp trong tài liệu của trung tâm."

        # Stage 2 (Cross-Encoder Rerank): Dùng Jina API / FlashRank chấm điểm lại và lọc Top 3
        candidates = [dict(row) for row in results]
        reranked_results = reranker.rerank(query=query, documents=candidates, top_k=3)

        formatted_results = []
        for idx, row in enumerate(reranked_results, 1):
            rerank_pct = round(row["rerank_score"] * 100, 1)
            vector_pct = round(row["similarity"] * 100, 1)
            formatted_results.append(
                f"[S{idx}] (Nguồn: Quy chế NextStep #chunk-{row['id']} | Rerank: {rerank_pct}% | Vector: {vector_pct}%):\n{row['content']}"
            )

        # Stage 3 (Hybrid GraphRAG - Slide 47): Bổ sung chuỗi suy luận đa bước từ Knowledge Graph (NetworkX)
        graph_context = knowledge_graph.format_graph_context(query, max_hops=2)

        output_parts = ["=== BẰNG CHỨNG VĂN BẢN (VECTOR + RERANK) ===", "\n\n".join(formatted_results)]
        if graph_context:
            output_parts.append("=== MẠNG LƯỚI QUAN HỆ ĐA BƯỚC (KNOWLEDGE GRAPH) ===\n" + graph_context)

        final_output = "\n\n".join(output_parts)
        if cache_key:
            _policy_cache[cache_key] = final_output
        return final_output
    except Exception as e:
        return f"Lỗi khi tra cứu tài liệu chính sách qua pgvector & reranker: {str(e)}"
