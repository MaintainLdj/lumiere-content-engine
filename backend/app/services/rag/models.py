"""RAG 知识库的数据库表模型（SQLAlchemy ORM）。

两张表：
- kb_documents : 文档级元数据（一篇文章一行）
- kb_chunks    : 文档切片（一篇文章会被切成多个片段，每片带向量 + 分词索引）

依赖说明：
- pgvector.sqlalchemy.Vector  : PostgreSQL pgvector 扩展的向量列类型（VECTOR(1024)）
- postgresql.TSVECTOR         : PostgreSQL 原生全文检索的列类型（存 jieba 分词结果）
"""

from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import declarative_base

# pgvector 提供的 SQLAlchemy 向量列类型
from pgvector.sqlalchemy import Vector

# 本模块独立的 Base（项目之前没有 ORM 模型，这里是第一份）
Base = declarative_base()


class KBDocument(Base):
    """知识库文档表：一篇爬取/录入的文章对应一行。"""

    __tablename__ = "kb_documents"

    # 主键，数据库自增
    id = Column(Integer, primary_key=True, autoincrement=True)
    # 文章标题（爬取时取自网页 <title>）
    title = Column(Text, nullable=False)
    # 文章来源 URL（可追溯原文出处）
    source_url = Column(Text, default="")
    # 创建时间（数据库自动填充）
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class KBChunk(Base):
    """知识库切片表：文章正文切分后的片段，每片带向量与分词索引。

    切片（chunk）是 RAG 的标准做法：整篇文章太长无法直接作为 LLM 参考，
    切成 ~500 字的小片段后按语义/关键词检索，只把最相关的几片注入 prompt。
    """

    __tablename__ = "kb_chunks"

    # 主键，数据库自增
    id = Column(Integer, primary_key=True, autoincrement=True)
    # 所属文档 id；文档删除时级联删除所有切片
    document_id = Column(
        Integer,
        ForeignKey("kb_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    # 片段正文内容
    content = Column(Text, nullable=False)
    # 片段向量（1024 维，与 .env 的 EMBEDDING_DIM 保持一致）
    embedding = Column(Vector(1024))
    # 片段分词结果（jieba 分词后空格连接，存为 tsvector 供关键词全文检索）
    keywords = Column(TSVECTOR)
    # 创建时间（数据库自动填充）
    created_at = Column(DateTime(timezone=True), server_default=func.now())
