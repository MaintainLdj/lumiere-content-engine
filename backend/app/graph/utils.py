"""数据持久化核心模块：管理 LangGraph 的 Checkpointer。

- PostgreSQL 模式（默认）：AsyncPostgresSaver + AsyncConnectionPool，
  进程重启后工作流状态可恢复（首次运行自动建表）。
- Mock 模式：MemorySaver（内存版），通过环境变量 USE_MOCK_CHECKPOINTER=true 启用。
"""

from __future__ import annotations

import os
from typing import Union

import psycopg
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool

from app.core.config import settings

# 是否使用 Mock 模式 (内存 Checkpointer)
# 通过环境变量 USE_MOCK_CHECKPOINTER 控制，默认为 False（使用 PostgreSQL）
USE_MOCK_CHECKPOINTER = os.getenv(
    "USE_MOCK_CHECKPOINTER", "false").lower() == "true"

# 全局 Checkpointer 实例
_checkpointer: Union[MemorySaver, AsyncPostgresSaver, None] = None

# 全局连接池实例 (PostgreSQL 模式使用)
_connection_pool: AsyncConnectionPool | None = None


def _build_conninfo() -> str:
    """把 SQLAlchemy 的 postgresql+asyncpg:// URL 转成 psycopg 兼容的 postgresql://。"""
    return settings.DATABASE_URL.replace("+asyncpg", "")


async def setup_checkpointer() -> BaseCheckpointSaver:
    """初始化（单例）并返回 Checkpointer。

    - PostgreSQL 模式：独立 autocommit 连接执行 setup() 建表，
      连接池承载正常读写（AsyncPostgresSaver + AsyncConnectionPool）
    - Mock 模式：MemorySaver，仅内存，进程重启状态丢失
    """
    global _checkpointer, _connection_pool

    if _checkpointer is not None:
        return _checkpointer

    if USE_MOCK_CHECKPOINTER:
        _checkpointer = MemorySaver()
        print("📝 使用 MemorySaver (内存模式) - 数据不会持久化")
        return _checkpointer

    conninfo = _build_conninfo()
    print(f"📦 连接 PostgreSQL: {conninfo.split('@')[-1]}")

    # 1) 用独立 autocommit 连接执行 setup()（建表建索引）
    #    CREATE INDEX CONCURRENTLY 不能在事务块中运行，独立 autocommit 连接最稳妥
    async with await psycopg.AsyncConnection.connect(conninfo, autocommit=True) as setup_conn:
        await AsyncPostgresSaver(setup_conn).setup()
        print("✅ Checkpointer 表结构已创建/验证")

    # 2) 连接池只承载正常读写，参数显式可控
    _connection_pool = AsyncConnectionPool(
        conninfo=conninfo,
        min_size=1,
        max_size=10,
        open=False,
        kwargs={"autocommit": True},
    )
    await _connection_pool.open()
    _checkpointer = AsyncPostgresSaver(_connection_pool)
    print("✅ PostgreSQL Checkpointer 初始化成功 - 数据将持久化到数据库")
    return _checkpointer


async def shutdown_checkpointer() -> None:
    """应用关闭时释放资源。"""
    global _checkpointer, _connection_pool
    _checkpointer = None
    if _connection_pool is not None:
        await _connection_pool.close()
        _connection_pool = None
