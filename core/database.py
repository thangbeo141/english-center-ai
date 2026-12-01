from contextlib import contextmanager
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from core.config import settings

_connection_pool = None

def get_pool():
    global _connection_pool
    if _connection_pool is None:
        if not settings.DATABASE_URL:
            raise ValueError("Chưa cấu hình DATABASE_URL trong file .env!")
        # Khởi tạo ThreadedConnectionPool: tối thiểu 1, tối đa 10 kết nối dùng chung
        _connection_pool = pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=10,
            dsn=settings.DATABASE_URL
        )
    return _connection_pool

@contextmanager
def get_db_cursor():
    """
    Context manager quản lý mượn và trả kết nối từ Pool an toàn,
    tránh rò rỉ (leak) kết nối vào Neon PostgreSQL.
    """
    p = get_pool()
    conn = p.getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        p.putconn(conn)
