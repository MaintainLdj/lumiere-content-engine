"""重排序（Rerank）服务层。

为什么需要 rerank：
    混合检索的两路结果（向量 + 关键词）经过 RRF 融合后，顺序仍然比较"粗糙"，
    因为向量相似度和关键词命中都只是粗粒度的相关性信号。
    rerank 模型（gte-rerank-v2）会对 query 与每个候选片段做精细的语义打分，
    把真正相关的片段排到最前面，最终只把 top-K 注入 LLM prompt。

实现：
- DashScopeRerankProvider : 调百炼 DashScope 原生 rerank API（注意：这不是
                             OpenAI 兼容接口，是 DashScope 自有格式，用 httpx 直调）
- MockRerankProvider       : 不调 API，保持 RRF 融合顺序直接截断

降级策略：rerank 调用失败时，上层检索器直接使用 RRF 融合顺序，不阻塞主流程。
"""

from __future__ import annotations

from functools import lru_cache
from typing import Protocol

import httpx

from app.core.config import settings
from app.services.rag.net import get_ssl_verify


class RerankProvider(Protocol):
    """Rerank 服务的统一接口。"""

    async def rerank(
        self, query: str, documents: list[str], top_n: int
    ) -> list[tuple[int, float]]:
        """对 documents 与 query 的相关性打分并排序。

        返回 [(documents 中的原始下标, 相关性分数)]，按分数从高到低排列，
        最多返回 top_n 个。
        """
        ...


class DashScopeRerankProvider:
    """百炼 DashScope 原生 rerank API 实现（gte-rerank-v2 模型）。

    接口：POST {RERANK_BASE_URL}/services/rerank/gte-rerank/gte-rerank
    请求体：
    {
        "model": "gte-rerank-v2",
        "input": {"query": "...", "documents": ["片段1", "片段2", ...]},
        "parameters": {"top_n": 5, "return_documents": false}
    }
    响应体：
    {"output": {"results": [{"index": 2, "relevance_score": 0.95}, ...]}}
    """

    def __init__(self) -> None:
        # API key 优先用 RERANK_API_KEY；没配则复用 LLM_API_KEY
        self._api_key = settings.RERANK_API_KEY or settings.LLM_API_KEY
        self._base_url = settings.RERANK_BASE_URL.rstrip("/")
        self._model = settings.RERANK_MODEL

    async def rerank(
        self, query: str, documents: list[str], top_n: int
    ) -> list[tuple[int, float]]:
        # DashScope rerank 的固定路径（原生接口，非 OpenAI 兼容）
        url = f"{self._base_url}/services/rerank/gte-rerank/gte-rerank"
        payload = {
            "model": self._model,
            "input": {"query": query, "documents": documents},
            "parameters": {"top_n": top_n, "return_documents": False},
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}

        # verify 按 .env 的 RAG_SSL_VERIFY 决定是否校验证书
        # （本机网络对阿里云域名有 TLS 拦截，需跳过校验）
        async with httpx.AsyncClient(timeout=60, verify=get_ssl_verify()) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            results = resp.json()["output"]["results"]

        # 把响应转成统一的 [(原始下标, 分数)] 结构（已按分数降序）
        return [(item["index"], item["relevance_score"]) for item in results]


class MockRerankProvider:
    """Mock Rerank 实现：不调 API，按 RRF 融合时的既有顺序截断。

    RRF 融合结果本身已经把"两路都命中"的片段排前面了，
    mock 模式下直接保留这个顺序即可演示完整链路。
    """

    async def rerank(
        self, query: str, documents: list[str], top_n: int
    ) -> list[tuple[int, float]]:
        # 保持原顺序，给一个递减的假分数，取前 top_n 个
        return [
            (i, 1.0 - i * 0.01) for i in range(min(top_n, len(documents)))
        ]


@lru_cache(maxsize=1)
def get_rerank_provider() -> RerankProvider:
    """返回 Rerank 实例（单例），按 .env 的 RAG_PROVIDER 切换。"""
    if settings.RAG_PROVIDER.lower() == "mock":
        return MockRerankProvider()
    return DashScopeRerankProvider()
