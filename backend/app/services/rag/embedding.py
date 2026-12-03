"""Embedding 服务层：把文本转成向量。

工作方式（与 LLM 服务层同风格，通过 .env 切换实现）：
- DashScopeEmbeddingProvider : 调百炼 DashScope 的 OpenAI 兼容 /embeddings 接口
                                （模型 text-embedding-v4，1024 维）
- MockEmbeddingProvider       : 本地 mock，不调真实 API。用文本 MD5 做随机种子
                                生成确定性伪向量 —— 同一段文本永远得到同一个向量，
                                方便不开 API 时完整跑通 RAG 链路

节点/脚本代码统一通过 get_embedding_provider() 拿实例，不关心具体实现。
"""

from __future__ import annotations

import hashlib  # 用于计算文本 MD5（mock 向量的随机种子）
import math
import random
from functools import lru_cache
from typing import Protocol

import httpx  # 异步 HTTP 客户端，调 DashScope 接口

from app.core.config import settings
from app.services.rag.net import get_ssl_verify

# DashScope 的 embeddings 接口单次请求最多接受 10 条文本，超了要分批
_DASHSCOPE_BATCH_SIZE = 10


class EmbeddingProvider(Protocol):
    """Embedding 服务的统一接口（结构化类型，无需显式继承）。"""

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """批量把文本转成向量，返回与输入顺序一一对应的向量列表。"""
        ...


class DashScopeEmbeddingProvider:
    """百炼 DashScope Embedding 实现（OpenAI 兼容接口）。

    接口：POST {EMBEDDING_BASE_URL}/embeddings
    请求体：{"model": ..., "input": [...], "dimensions": 1024}
    """

    def __init__(self) -> None:
        # API key 优先用 EMBEDDING_API_KEY；没配则复用 LLM_API_KEY
        # （百炼的 key 是通用的，chat / embedding 都能用同一把）
        self._api_key = settings.EMBEDDING_API_KEY or settings.LLM_API_KEY
        # 接口地址，去掉末尾多余的 /，后面拼 /embeddings
        self._base_url = settings.EMBEDDING_BASE_URL.rstrip("/")
        self._model = settings.EMBEDDING_MODEL

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """批量生成向量；超过单次 10 条限制时自动分批请求。"""
        vectors: list[list[float]] = []

        # 按 DashScope 的批量上限分批调用
        for start in range(0, len(texts), _DASHSCOPE_BATCH_SIZE):
            batch = texts[start: start + _DASHSCOPE_BATCH_SIZE]

            # 请求体：OpenAI 兼容的 embeddings 格式，显式指定维度
            payload = {
                "model": self._model,
                "input": batch,
                "dimensions": settings.EMBEDDING_DIM,
                "encoding_format": "float",
            }
            # 鉴权头：Bearer token 方式
            headers = {"Authorization": f"Bearer {self._api_key}"}

            # 发起异步请求（超时 60 秒，embedding 接口一般很快）
            # verify 按 .env 的 RAG_SSL_VERIFY 决定是否校验证书
            # （本机网络对阿里云域名有 TLS 拦截，需跳过校验）
            async with httpx.AsyncClient(timeout=60, verify=get_ssl_verify()) as client:
                resp = await client.post(
                    f"{self._base_url}/embeddings",
                    json=payload,
                    headers=headers,
                )
                # 非 2xx 状态码直接抛异常（上层捕获后降级）
                resp.raise_for_status()
                data = resp.json()["data"]

            # 按 index 字段排序，保证返回向量顺序与输入文本顺序一致
            data.sort(key=lambda item: item["index"])
            vectors.extend(item["embedding"] for item in data)

        return vectors


class MockEmbeddingProvider:
    """Mock Embedding 实现：本地哈希伪向量，不调真实 API。

    原理：把文本的 MD5 作为随机数种子，生成正态分布向量并归一化。
    同一段文本永远得到同一个向量，因此 mock 模式下
    "内容相同的片段"之间余弦距离为 0，向量检索链路可以完整演示。
    """

    async def embed(self, texts: list[str]) -> list[list[float]]:
        results: list[list[float]] = []
        for text in texts:
            # 用文本哈希做种子 → 确定性伪随机向量
            rng = random.Random(hashlib.md5(text.encode("utf-8")).hexdigest())
            vec = [rng.gauss(0, 1) for _ in range(settings.EMBEDDING_DIM)]
            # 归一化为单位向量（模拟真实 embedding 特性，余弦距离才稳定）
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            results.append([x / norm for x in vec])
        return results


@lru_cache(maxsize=1)
def get_embedding_provider() -> EmbeddingProvider:
    """返回 Embedding 实例（单例），按 .env 的 RAG_PROVIDER 切换。"""
    if settings.RAG_PROVIDER.lower() == "mock":
        return MockEmbeddingProvider()
    # 非 mock 一律走 DashScope 实现（后续可扩展其他厂商）
    return DashScopeEmbeddingProvider()
