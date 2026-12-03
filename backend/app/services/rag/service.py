"""RAG 知识库服务（对外统一入口）。

职责编排：
- add_document : 文章文本 → 滑动窗口切片 → jieba 分词 → 批量向量化 → 落库
- search       : 混合检索（向量 + 关键词 → RRF 融合 → rerank 精排）

上层使用方式（节点/脚本统一这样拿实例）：
    from app.services.rag import get_rag_service
    rag = get_rag_service()
"""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import func, insert

from app.core.config import settings
from app.core.db import AsyncSessionLocal
from app.services.rag.embedding import get_embedding_provider
from app.services.rag.models import KBChunk, KBDocument
from app.services.rag.retriever import HybridRetriever, tokenize


def split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """滑动窗口切片，并尽量在句子边界断开。

    - chunk_size : 每片目标长度（字符数）
    - overlap    : 相邻两片的重叠长度（保证跨片的语义不断裂）

    中文没有空格分词，按字符切即可；但句子被拦腰斩断会破坏语义，
    所以每片先按目标长度取，再往前找最近的句号/问号/感叹号/换行断开。
    """
    if len(text) <= chunk_size:
        return [text] if text.strip() else []

    chunks: list[str] = []
    start = 0
    # 段落分隔符集合（用来找自然的断句点）
    sentence_ends = "。！？!?\n"

    while start < len(text):
        end = start + chunk_size
        if end < len(text):
            # 在切片末尾往前回溯，找最近的句子边界（最多回看 chunk_size 的一半）
            window = text[start:end]
            cut = max(window.rfind(ch) for ch in sentence_ends)
            # 找到了合理边界（且不至于切得太短）就在边界处断开
            if cut > chunk_size // 2:
                end = start + cut + 1

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        # 下一片从 (end - overlap) 开始，保留少量重叠
        start = end - overlap

    return chunks


class RAGService:
    """RAG 知识库服务：入库 + 检索的编排层。"""

    def __init__(self) -> None:
        # 检索器无状态，可以直接实例化
        self._retriever = HybridRetriever()

    async def add_document(
        self, title: str, content: str, source_url: str = ""
    ) -> int:
        """把一篇文章存入知识库。

        流程：切片 → 分词 → 向量化 → 写入 kb_documents + kb_chunks
        返回新建文档的 id。
        """
        if not content or not content.strip():
            raise ValueError("文章内容为空，无法入库")

        # ===== 1. 切片 =====
        pieces = split_text(
            content,
            chunk_size=settings.RAG_CHUNK_SIZE,
            overlap=settings.RAG_CHUNK_OVERLAP,
        )
        if not pieces:
            raise ValueError("切片结果为空，无法入库")

        # ===== 2. 批量向量化（所有片段一次调 embedding 服务）=====
        embedding_provider = get_embedding_provider()
        vectors = await embedding_provider.embed(pieces)

        # ===== 3. 写库 =====
        async with AsyncSessionLocal() as session:
            # 3.1 先写文档元数据行
            doc = KBDocument(title=title, source_url=source_url)
            session.add(doc)
            # flush 让数据库生成 doc.id，后面切片要引用它
            await session.flush()

            # 3.2 逐片写 kb_chunks
            for piece, vec in zip(pieces, vectors):
                # jieba 分词 → 存为 tsvector 全文索引
                kw_text = tokenize(piece)
                stmt = insert(KBChunk).values(
                    document_id=doc.id,
                    content=piece,
                    # pgvector 的 Vector 列直接接受 list[float]
                    embedding=vec,
                    # to_tsvector('simple', ...) 在数据库端生成 tsvector 列值
                    keywords=func.to_tsvector(
                        "simple", kw_text) if kw_text else None,
                )
                await session.execute(stmt)

            # 提交事务
            await session.commit()
            return doc.id

    async def search(self, query: str, top_k: int | None = None) -> list[dict]:
        """混合检索：返回与 query 最相关的片段（含标题/来源/分数）。

        检索器内部已处理 rerank 失败降级；这里对空查询直接返回空。
        """
        if not query or not query.strip():
            return []
        return await self._retriever.search(query, top_k)

    async def search_texts(self, query: str, top_k: int | None = None) -> list[str]:
        """便捷方法：只返回片段正文列表（给 prompt 注入用）。"""
        results = await self.search(query, top_k)
        return [item["content"] for item in results]


@lru_cache(maxsize=1)
def get_rag_service() -> RAGService:
    """返回 RAGService 单例。"""
    return RAGService()
