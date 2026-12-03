import psycopg
from psycopg_pool import AsyncConnectionPool

from app.config import settings

pool: AsyncConnectionPool | None = None


async def init_pool() -> None:
    global pool
    pool = AsyncConnectionPool(conninfo=settings.database_url, open=False, timeout=3)
    await pool.open()


async def close_pool() -> None:
    if pool is not None:
        await pool.close()


async def check_db() -> bool:
    """Честная проверка готовности: SELECT 1 с таймаутом."""
    if pool is None:
        return False
    try:
        async with pool.connection(timeout=3) as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT 1")
                await cur.fetchone()
        return True
    except Exception:
        return False
