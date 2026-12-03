"""混合检索器（Hybrid Retrieval）。

检索三步走：
    1. 双路召回：语义检索（向量）+ 关键词检索（全文检索）各召回 RAG_RECALL_K 条
    2. RRF 融合：Reciprocal Rank Fusion，把两路的排名融合成一个总分
    3. rerank 精排：调 rerank 模型对候选片段精细打分，取 top-K

中文关键词检索说明：
    PostgreSQL 原生全文检索不带中文分词器（zhparser 需额外安装扩展），
    所以这里在 Python 端用 jieba 分词，把分好的词以空格连接后，
    存入 / 查询 'simple' 模式的 tsvector —— 这是中文场景的常见做法。
"""

from __future__ import annotations

from collections import defaultdict

import jieba  # 中文分词库
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import AsyncSessionLocal
from app.services.rag.embedding import get_embedding_provider
from app.services.rag.models import KBChunk, KBDocument
from app.services.rag.reranker import get_rerank_provider

# RRF 的平滑常数，60 是论文中的标准经验值
_RRF_K = 60

# jieba 是惰性加载的：首次分词时会加载词典，提前触发避免首次查询变慢
jieba.initialize()


def tokenize(text: str) -> str:
    """jieba 中文分词，返回空格分隔的词串。

    这个词串有两个用途：
    - 入库时喂给 to_tsvector('simple', ...) 生成全文检索索引
    - 查询时喂给 plainto_tsquery('simple', ...) 构造检索条件
    """
    words = jieba.lcut(text)
    # 过滤掉纯空白词，再用空格拼接
    return " ".join(w.strip() for w in words if w.strip())


class HybridRetriever:
    """混合检索器：向量检索 + 关键词检索 → RRF 融合 → rerank 精排。"""

    async def search(self, query: str, top_k: int | None = None) -> list[dict]:
        """混合检索完整流程（对外主入口）。

        返回片段列表，每项包含：
        - content    : 片段正文
        - title      : 所属文章标题
        - source_url : 原文链接
        - score      : 最终得分（rerank 分数或 RRF 分数）
        """
        top_k = top_k or settings.RAG_TOP_K

        # ===== 第 1 步：双路召回（同一个 session，减少连接开销）=====
        async with AsyncSessionLocal() as session:
            semantic_rows = await self._semantic_search(
                session, query, settings.RAG_RECALL_K
            )
            keyword_rows = await self._keyword_search(
                session, query, settings.RAG_RECALL_K
            )

        # ===== 第 2 步：RRF 融合 =====
        fused = self.rrf_fuse(semantic_rows, keyword_rows)
        if not fused:
            return []

        # ===== 第 3 步：rerank 精排 =====
        # 送进 rerank 的候选数取 top_k 的 3 倍（至少 10 条），
        # 给精排模型足够的挑选余地
        candidate_count = max(top_k * 3, 10)
        candidates = fused[:candidate_count]

        try:
            reranker = get_rerank_provider()
            docs = [chunk.content for chunk, _, _ in candidates]
            ranked = await reranker.rerank(query, docs, top_n=top_k)
            # 把 rerank 返回的候选下标映射回片段信息
            results = [
                {
                    "content": candidates[idx][0].content,
                    "title": candidates[idx][1].title,
                    "source_url": candidates[idx][1].source_url,
                    "score": score,
                }
                for idx, score in ranked
            ]
        except Exception:
            # rerank 失败（API 不可用/额度不足等）→ 降级：直接用 RRF 顺序截断
            results = [
                {
                    "content": chunk.content,
                    "title": doc.title,
                    "source_url": doc.source_url,
                    "score": score,
                }
                for chunk, doc, score in candidates[:top_k]
            ]

        return results

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------

    async def _semantic_search(
        self, session: AsyncSession, query: str, k: int
    ) -> list[tuple[KBChunk, KBDocument]]:
        """语义检索：query 向量化后，按余弦距离取最近的 k 个切片。

        pgvector 的 <=> 操作符是余弦距离（越小越相似），
        SQLAlchemy 里对应 embedding.cosine_distance(vec)，走 HNSW 索引加速。
        join 文档表是为了拿标题和来源 URL。
        """
        # 1. 把查询文本转成向量
        embedding_provider = get_embedding_provider()
        query_vec = (await embedding_provider.embed([query]))[0]

        # 2. 向量近邻查询
        stmt = (
            select(KBChunk, KBDocument)
            .join(KBDocument, KBChunk.document_id == KBDocument.id)
            .order_by(KBChunk.embedding.cosine_distance(query_vec))
            .limit(k)
        )
        rows = (await session.execute(stmt)).all()
        # rows 是 [(chunk, document), ...] 的元组列表
        return list(rows)

    async def _keyword_search(
        self, session: AsyncSession, query: str, k: int
    ) -> list[tuple[KBChunk, KBDocument]]:
        """关键词检索：query 分词后走 PostgreSQL 全文检索（tsvector @@ tsquery）。

        ts_rank 给命中结果打相关性分（命中词越多越靠前），按分数降序取前 k 个。
        """
        # 1. 分词（和入库时同一套分词逻辑，保证检索能匹配上）
        tokens = tokenize(query)
        if not tokens:
            return []

        # 2. 构造 tsquery：plainto_tsquery 会把空格分隔的词串转成 & 连接的查询
        tsquery = func.plainto_tsquery("simple", tokens)

        # 3. 全文检索 + ts_rank 排序（走 GIN 索引加速）
        stmt = (
            select(KBChunk, KBDocument)
            .join(KBDocument, KBChunk.document_id == KBDocument.id)
            .where(KBChunk.keywords.op("@@")(tsquery))
            .order_by(func.ts_rank(KBChunk.keywords, tsquery).desc())
            .limit(k)
        )
        rows = (await session.execute(stmt)).all()
        return list(rows)

    @staticmethod
    def rrf_fuse(
        *result_lists: list[tuple[KBChunk, KBDocument]],
    ) -> list[tuple[KBChunk, KBDocument, float]]:
        """RRF（倒数排名融合）：把多路检索的排名融合成一个总分。

        公式：score = Σ 1 / (RRF_K + rank)
        其中 rank 从 0 开始。某片段在越多的路、越靠前的位置出现，分数越高。
        好处：不同检索路的分数尺度不同（余弦距离 vs ts_rank）没法直接相加，
        但"排名"的尺度是统一的，用排名融合最稳。
        """
        scores: dict[int, float] = defaultdict(float)
        seen: dict[int, tuple[KBChunk, KBDocument]] = {}

        for results in result_lists:
            for rank, (chunk, doc) in enumerate(results):
                scores[chunk.id] += 1.0 / (_RRF_K + rank)
                seen[chunk.id] = (chunk, doc)

        # 按融合分数从高到低排序
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        return [(seen[cid][0], seen[cid][1], score) for cid, score in ranked]
