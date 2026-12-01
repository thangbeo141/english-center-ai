import os
import psycopg2
from dotenv import load_dotenv
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings

load_dotenv()

def ingest_pdf():
    pdf_path = "data/noi_quy_chinh_sach_nextstep.pdf"
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"Không tìm thấy file {pdf_path}")

    db_url = os.getenv("DATABASE_URL")
    api_key = os.getenv("OPENROUTER_API_KEY")

    if not db_url or not api_key:
        raise ValueError("Thiếu DATABASE_URL hoặc OPENROUTER_API_KEY trong .env!")

    print("1. Đang trích xuất văn bản từ file PDF...")
    reader = PdfReader(pdf_path)
    full_text = ""
    for idx, page in enumerate(reader.pages):
        text = page.extract_text()
        if text:
            full_text += f"\n[Trang {idx+1}]\n" + text

    print(f"-> Tổng độ dài văn bản: {len(full_text)} ký tự")

    print("2. Đang phân đoạn tài liệu (Chunking)...")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=450,
        chunk_overlap=60,
        separators=["\n\n", "\n", "ĐIỀU ", ". ", " "]
    )
    chunks = splitter.split_text(full_text)
    print(f"-> Đã chia thành {len(chunks)} đoạn văn bản (chunks)")

    print("3. Khởi tạo mô hình Embedding (OpenRouter openai/text-embedding-3-small, 1536 chiều)...")
    embeddings = OpenAIEmbeddings(
        model="openai/text-embedding-3-small",
        openai_api_key=api_key,
        openai_api_base="https://openrouter.ai/api/v1"
    )

    print("4. Kết nối Neon PostgreSQL và khởi tạo bảng vector...")
    conn = psycopg2.connect(db_url)
    cur = conn.cursor()

    # Bật extension vector
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    # Xóa dữ liệu cũ và tạo bảng lưu trữ chunks & vector embedding
    cur.execute("""
        CREATE TABLE IF NOT EXISTS policy_documents (
            id SERIAL PRIMARY KEY,
            content TEXT NOT NULL,
            metadata JSONB DEFAULT '{}'::jsonb,
            embedding vector(1536)
        );
    """)
    # Xóa sạch bản ghi cũ để nạp mới
    cur.execute("TRUNCATE TABLE policy_documents;")
    conn.commit()

    print("5. Đang tính toán Vector Embeddings và nạp vào Neon...")
    for idx, chunk in enumerate(chunks):
        vec = embeddings.embed_query(chunk)
        cur.execute(
            "INSERT INTO policy_documents (content, metadata, embedding) VALUES (%s, %s, %s);",
            (chunk, f'{{"source": "noi_quy_chinh_sach_nextstep.pdf", "chunk_index": {idx}}}', vec)
        )
        print(f"   ✓ Đã nạp đoạn {idx+1}/{len(chunks)}")

    # Tạo chỉ mục HNSW để tìm kiếm cực nhanh
    cur.execute("""
        CREATE INDEX IF NOT EXISTS policy_documents_embedding_hnsw_idx 
        ON policy_documents 
        USING hnsw (embedding vector_cosine_ops);
    """)
    conn.commit()
    cur.close()
    conn.close()

    print(f"\n🎉 HOÀN TẤT! Đã nạp thành công {len(chunks)} đoạn vector vào Neon pgvector!")

if __name__ == "__main__":
    ingest_pdf()
