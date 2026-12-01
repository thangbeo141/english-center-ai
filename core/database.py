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
            dsn=settings.DATABASE_URL,
        )
    return _connection_pool


@contextmanager
def get_db_cursor():
    """
    Context manager quản lý mượn và trả kết nối từ Pool an toàn.
    Tự động phát hiện và làm mới kết nối nếu Neon Serverless vừa ngủ dậy làm đứt SSL.
    """
    p = get_pool()
    conn = p.getconn()
    try:
        # Kiểm tra kết nối còn sống không trước khi giao cho tool
        if conn.closed:
            p.putconn(conn, close=True)
            conn = p.getconn()
        else:
            try:
                with conn.cursor() as ping_cur:
                    ping_cur.execute("SELECT 1;")
            except (psycopg2.OperationalError, psycopg2.InterfaceError):
                p.putconn(conn, close=True)
                conn = p.getconn()

        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            yield cur
        conn.commit()
    except Exception:
        if not conn.closed:
            conn.rollback()
        raise
    finally:
        p.putconn(conn, close=bool(conn.closed))
