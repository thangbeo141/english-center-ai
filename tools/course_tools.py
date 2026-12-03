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
    Chỉ dùng để XEM thông tin, mô tả và học phí tất cả các khóa học của Trung tâm Tiếng Anh NextStep từ Neon DB.
    KHÔNG dùng công cụ này thay cho việc đăng ký; nếu người dùng muốn ĐĂNG KÝ / GHI DANH, hãy gọi `prepare_course_enrollment`.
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


def make_prepare_enrollment_tool(user_role: str = "guest", user_id: int | None = None):
    """
    Factory tạo Tool đề xuất đăng ký khóa học (Human-in-the-Loop).
    user_role và user_id được khóa cứng ở phía server từ JWT để chống Prompt Injection giả mạo danh tính.
    Tool CHỈ kiểm tra điều kiện và tạo yêu cầu xác nhận, tuyệt đối KHÔNG tự ghi vào DB.
    """

    @tool
    def prepare_course_enrollment(course_query: str) -> str:
        """
        Gọi công cụ này để tạo thẻ bấm "Đăng ký ngay" (Human-in-the-Loop) cho học viên hoặc nút Đăng nhập cho khách:
        1. Khi người dùng nói muốn ĐĂNG KÝ / GHI DANH khóa học.
        2. Khi bạn vừa tư vấn/giới thiệu xong 1 khóa học phù hợp nhất với nhu cầu/mục tiêu của người dùng (gọi kèm ngay sau `get_available_courses` để hiện nút đăng ký ở ngay câu trả lời đầu tiên).
        Tham số `course_query`: tên khóa học hoặc mã ID khóa học (ví dụ: "Luyện thi IELTS mục tiêu 7.5+", "Toeic 500+", hoặc "4").
        """
        try:
            course = None
            q = (course_query or "").strip()
            with get_db_cursor() as cur:
                if q.isdigit():
                    cur.execute(
                        "SELECT id, title, price FROM courses WHERE id = %s;",
                        (int(q),),
                    )
                    course = cur.fetchone()
                elif q:
                    cur.execute("SELECT id, title, price FROM courses ORDER BY id ASC;")
                    all_courses = cur.fetchall()
                    q_low = q.lower()
                    q_tokens = [t for t in q_low.split() if len(t) >= 2]
                    best_score = 0
                    for c in all_courses:
                        title_low = c["title"].lower()
                        if q_low in title_low or title_low in q_low:
                            course = c
                            break
                        score = sum(1 for tok in q_tokens if tok in title_low)
                        if score > best_score:
                            best_score = score
                            course = c

            if not course:
                return json.dumps(
                    {
                        "status": "NOT_FOUND",
                        "message": f"Không tìm thấy khóa học phù hợp với '{course_query}'. Hãy gọi get_available_courses để xem danh sách chính xác.",
                    },
                    ensure_ascii=False,
                )

            price_val = float(course["price"]) if course["price"] is not None else 0
            price_text = f"{price_val:,.0f} VNĐ".replace(",", ".")

            if user_role == "guest" or not user_id:
                return json.dumps(
                    {
                        "status": "AUTH_REQUIRED",
                        "action_type": "login_required",
                        "course_id": course["id"],
                        "course_title": course["title"],
                        "price": price_text,
                        "message": "Người dùng chưa đăng nhập tài khoản học viên. Hãy mời họ đăng nhập để xác nhận đăng ký khóa học này.",
                    },
                    ensure_ascii=False,
                )

            if user_role != "student":
                return json.dumps(
                    {
                        "status": "ROLE_NOT_ALLOWED",
                        "message": "Chỉ tài khoản vai trò Học viên (student) mới có thể tự đăng ký khóa học.",
                    },
                    ensure_ascii=False,
                )

            with get_db_cursor() as cur:
                cur.execute(
                    "SELECT id FROM enrollments WHERE user_id = %s AND course_id = %s;",
                    (user_id, course["id"]),
                )
                existing = cur.fetchone()

            if existing:
                return json.dumps(
                    {
                        "status": "ALREADY_ENROLLED",
                        "course_id": course["id"],
                        "course_title": course["title"],
                        "message": f"Học viên đã đăng ký khóa học '{course['title']}' trước đó rồi.",
                    },
                    ensure_ascii=False,
                )

            return json.dumps(
                {
                    "status": "CONFIRMATION_REQUIRED",
                    "action_type": "enroll_course",
                    "course_id": course["id"],
                    "course_title": course["title"],
                    "price": price_text,
                    "message": "Khóa học hợp lệ. Hãy tóm tắt tên khóa học, học phí và mời học viên bấm nút 'Đăng ký ngay' bên dưới.",
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps(
                {
                    "status": "ERROR",
                    "message": f"Lỗi kiểm tra thông tin đăng ký khóa học: {str(e)}",
                },
                ensure_ascii=False,
            )

    return prepare_course_enrollment


def make_get_my_courses_tool(user_role: str = "guest", user_id: int | None = None):
    """
    Factory tạo Tool tra cứu danh sách khóa học MÀ CHÍNH HỌC VIÊN ĐÓ ĐÃ ĐĂNG KÝ
    (truy vấn bảng enrollments JOIN courses theo user_id từ JWT).
    """

    @tool
    def get_my_enrolled_courses() -> str:
        """
        Tra cứu danh sách các khóa học mà học viên hiện tại ĐÃ ĐĂNG KÝ ghi danh (từ bảng enrollments).
        BẮT BUỘC gọi công cụ này khi người dùng hỏi: 'khóa học của tôi', 'tôi đã đăng ký khóa nào chưa',
        'tôi đang học những khóa nào'. KHÔNG dùng get_available_courses cho câu hỏi này.
        """
        if user_role == "guest" or not user_id:
            return json.dumps(
                {
                    "status": "AUTH_REQUIRED",
                    "message": "Bạn chưa đăng nhập, nên hệ thống chưa thể xem danh sách khóa học đã đăng ký của bạn.",
                },
                ensure_ascii=False,
            )

        if user_role != "student":
            return json.dumps(
                {
                    "status": "ROLE_NOT_ALLOWED",
                    "message": "Chỉ tài khoản vai trò Học viên (student) mới có danh sách khóa học đã đăng ký.",
                },
                ensure_ascii=False,
            )

        try:
            with get_db_cursor() as cur:
                cur.execute(
                    """
                    SELECT c.id, c.title, c.price, e.enrolled_at
                    FROM enrollments e
                    JOIN courses c ON e.course_id = c.id
                    WHERE e.user_id = %s
                    ORDER BY e.enrolled_at DESC;
                    """,
                    (user_id,),
                )
                rows = cur.fetchall()

            if not rows:
                return json.dumps(
                    {
                        "status": "EMPTY",
                        "enrolled_courses": [],
                        "message": "Hiện tại bạn CHƯA đăng ký khóa học nào tại trung tâm NextStep.",
                    },
                    ensure_ascii=False,
                )

            courses_list = []
            for r in rows:
                price_val = float(r["price"]) if r["price"] is not None else 0
                courses_list.append(
                    {
                        "id": r["id"],
                        "title": r["title"],
                        "price": f"{price_val:,.0f} VNĐ".replace(",", "."),
                        "enrolled_at": str(r["enrolled_at"]),
                    }
                )

            return json.dumps(
                {
                    "status": "OK",
                    "total": len(courses_list),
                    "enrolled_courses": courses_list,
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps(
                {"status": "ERROR", "message": f"Lỗi truy vấn khóa học của học viên: {str(e)}"},
                ensure_ascii=False,
            )

    return get_my_enrolled_courses
