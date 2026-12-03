import time
from contextlib import contextmanager
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from core.config import settings

_connection_pool = None
_last_verified_at = 0.0


def get_pool():
    global _connection_pool
    if _connection_pool is None:
        if not settings.DATABASE_URL:
            raise ValueError("Chưa cấu hình DATABASE_URL trong file .env!")
        _connection_pool = pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=10,
            dsn=settings.DATABASE_URL,
        )
    return _connection_pool


@contextmanager
def get_db_cursor():
    """
    Context manager quản lý kết nối Neon PostgreSQL an toàn và tốc độ cao:
    Chỉ ping SELECT 1 khi kết nối nghỉ quá 60 giây (tránh tốn round-trip thừa ở mọi request).
    """
    global _last_verified_at
    p = get_pool()
    conn = p.getconn()
    try:
        now = time.time()
        if conn.closed:
            p.putconn(conn, close=True)
            conn = p.getconn()
        elif now - _last_verified_at > 60:
            try:
                with conn.cursor() as ping_cur:
                    ping_cur.execute("SELECT 1;")
            except (psycopg2.OperationalError, psycopg2.InterfaceError):
                p.putconn(conn, close=True)
                conn = p.getconn()

        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            yield cur
        conn.commit()
        _last_verified_at = time.time()
    except Exception:
        if not conn.closed:
            conn.rollback()
        raise
    finally:
        p.putconn(conn, close=bool(conn.closed))
