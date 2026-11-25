"""Checkpointer 初始化。

当前使用 MemorySaver（内存版），无需数据库即可启动，便于先跑通流程。
以后配置好 PostgreSQL 后，把下面的实现换回 AsyncPostgresSaver 即可，
其他代码无需改动。
"""

from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver


async def setup_checkpointer() -> MemorySaver:
    """
    内存版 checkpointer：进程重启后状态会丢失，仅供本地开发跑通流程。

    未来切回 PostgreSQL：
        from psycopg_pool import AsyncConnectionPool
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        from app.core.config import settings

        conninfo = settings.DATABASE_URL.replace("+asyncpg", "")
        pool = AsyncConnectionPool(conninfo=conninfo, open=False, kwargs={"autocommit": True})
        await pool.open()
        checkpointer = AsyncPostgresSaver(pool)
        await checkpointer.setup()
        return checkpointer
    """
    return MemorySaver()
