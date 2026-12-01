import json
from cachetools import TTLCache
from langchain_core.tools import tool
from core.database import get_db_cursor
from core.config import settings

# Bộ nhớ đệm lưu danh sách khóa học trong 10 phút (TTL=600s), tối đa 5 kết quả
_course_cache = TTLCache(maxsize=5, ttl=settings.COURSE_CACHE_TTL)
CACHE_KEY = "all_active_courses"

@tool
def get_available_courses() -> str:
    """
    Tra cứu danh sách tất cả các khóa học chính thức trực tiếp từ Cơ sở dữ liệu của Trung tâm Tiếng Anh NextStep,
    bao gồm mã khóa học, tên khóa học, mô tả nội dung và giá học phí chính xác nhất.
    Công cụ này có tích hợp sẵn In-Memory TTL Cache 10 phút để giảm tải truy vấn Neon PostgreSQL.
    """
    # 1. Kiểm tra trong Cache trước
    if CACHE_KEY in _course_cache:
        return _course_cache[CACHE_KEY]

    try:
        # 2. Nếu chưa có trong cache -> Dùng Connection Pool query Neon
        with get_db_cursor() as cur:
            cur.execute("""
                SELECT 
                    id, 
                    title, 
                    COALESCE(description, 'Chưa có mô tả chi tiết.') AS description, 
                    price 
                FROM courses 
                ORDER BY id ASC;
            """)
            rows = cur.fetchall()

        formatted_courses = []
        for row in rows:
            price_val = float(row["price"]) if row["price"] is not None else 0
            formatted_courses.append({
                "id": row["id"],
                "title": row["title"],
                "description": row["description"],
                "price": f"{price_val:,.0f} VNĐ".replace(",", ".")
            })

        result_json = json.dumps(formatted_courses, ensure_ascii=False, indent=2)
        
        # 3. Lưu vào Cache để phục vụ các câu hỏi tiếp theo
        _course_cache[CACHE_KEY] = result_json
        return result_json
        
    except Exception as e:
        return f"Lỗi khi truy vấn Cơ sở dữ liệu Neon: {str(e)}"
