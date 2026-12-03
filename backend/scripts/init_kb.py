"""知识库初始化脚本（一次性运行）。

作用：在现有 PostgreSQL（aicontent 库）里启用 pgvector 扩展，
创建 kb_documents / kb_chunks 两张表以及向量索引 / 全文检索索引。

运行前提：
1. 本机 PostgreSQL 已安装 pgvector 扩展；macOS 未装的话先执行：
       brew install pgvector
   然后重启 PostgreSQL 服务（brew services restart postgresql）
2. .env 里 DATABASE_URL 指向正确的数据库

运行方式（在 backend 目录下）：
    python -m scripts.init_kb
"""

import asyncio

from sqlalchemy import text

from app.core.db import engine

# ===== DDL 语句（全部 IF NOT EXISTS：脚本可安全重复运行）=====

# 启用 pgvector 扩展（提供 VECTOR 类型和向量距离运算符 <=>）
DDL_EXT = "CREATE EXTENSION IF NOT EXISTS vector"

# 文档元数据表：一篇爬取/录入的文章一行
DDL_DOCUMENTS = """
CREATE TABLE IF NOT EXISTS kb_documents (
    id          SERIAL PRIMARY KEY,
    title       TEXT NOT NULL,
    source_url  TEXT DEFAULT '',
    created_at  TIMESTAMPTZ DEFAULT NOW()
)
"""

# 切片表：文章正文切成 ~500 字的小片段，每片带向量 + 全文索引
DDL_CHUNKS = """
CREATE TABLE IF NOT EXISTS kb_chunks (
    id           SERIAL PRIMARY KEY,
    document_id  INTEGER NOT NULL REFERENCES kb_documents(id) ON DELETE CASCADE,
    content      TEXT NOT NULL,
    embedding    VECTOR(1024),
    keywords     TSVECTOR,
    created_at   TIMESTAMPTZ DEFAULT NOW()
)
"""

# 向量索引：HNSW 结构，专为余弦距离 <=> 查询加速（数据量大时才明显，先建上）
DDL_INDEX_HNSW = """
CREATE INDEX IF NOT EXISTS idx_kb_chunks_embedding
ON kb_chunks USING hnsw (embedding vector_cosine_ops)
"""

# 全文检索索引：GIN 结构，加速 tsvector @@ tsquery 关键词查询
DDL_INDEX_GIN = """
CREATE INDEX IF NOT EXISTS idx_kb_chunks_keywords
ON kb_chunks USING gin (keywords)
"""


async def main() -> None:
    # engine.begin()：自动开启事务，任何一步失败整体回滚
    async with engine.begin() as conn:
        # 1. 启用 pgvector 扩展（没安装会报错，给出可操作的提示）
        try:
            await conn.execute(text(DDL_EXT))
        except Exception as exc:
            raise RuntimeError(
                "启用 pgvector 扩展失败 —— PostgreSQL 里还没有 pgvector。\n"
                "  macOS 安装：brew install pgvector\n"
                "  装完重启数据库服务：brew services restart postgresql\n"
                "  然后重新运行本脚本"
            ) from exc

        # 2. 建表（先文档表，后切片表：切片表外键依赖文档表）
        await conn.execute(text(DDL_DOCUMENTS))
        await conn.execute(text(DDL_CHUNKS))

        # 3. 建索引
        await conn.execute(text(DDL_INDEX_HNSW))
        await conn.execute(text(DDL_INDEX_GIN))

    print("✅ 知识库初始化完成：kb_documents / kb_chunks 表与索引已就绪")


if __name__ == "__main__":
    # asyncio.run：启动事件循环执行异步 main
    asyncio.run(main())
