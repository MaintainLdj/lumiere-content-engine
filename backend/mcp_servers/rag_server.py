"""RAG 知识库检索 MCP Server（端口 8003，配置项 MCP_RAG_PORT）。

暴露工具：
- search        : 知识库混合检索（语义 + 关键词 → RRF 融合 → 重排序）
- add_document  : 把纯文本文章存入知识库
- crawl_and_add : 输入网页 URL，自动抓取 → 提取正文 → LLM 清洗 → 入库

底层复用 app/services/rag/（RAGService 单例）与 scripts/crawl_articles.py
的抓取/清洗函数，行为与离线爬取脚本完全一致。

启动：cd backend && .venv/bin/python -m mcp_servers.rag_server
"""

from __future__ import annotations

# 1. 最先导入公共层：模块加载时执行 load_dotenv，把 .env 注入进程环境
from mcp_servers import common as _common  # noqa: F401

# 2. 再导入 MCP SDK 与业务模块
import httpx
from mcp.server.fastmcp import FastMCP

from app.core.config import settings
from app.services.rag import get_rag_service
from app.services.rag.net import get_ssl_verify
from scripts.crawl_articles import (
    HEADERS,
    MIN_CONTENT_LEN,
    clean_text,
    extract_article,
)

# MCP Server 实例
mcp = FastMCP(
    name="rag-service",
    instructions=(
        "知识库服务：对知识库做混合检索（语义+关键词+重排序）；"
        "支持把纯文本或网页文章存入知识库。"
    ),
    port=settings.MCP_RAG_PORT,
)


@mcp.tool()
async def search(query: str, top_k: int = 5) -> list[dict]:
    """知识库混合检索：返回与查询最相关的知识片段。

    Args:
        query: 检索问题或关键词，如「欧莱雅 美妆科技 转型」
        top_k: 返回片段数量，默认 5
    """
    rag = get_rag_service()
    return await rag.search(query, top_k)


@mcp.tool()
async def add_document(title: str, content: str, source_url: str = "") -> int:
    """把一篇纯文本文章存入知识库（自动切片/分词/向量化），返回文档 ID。

    Args:
        title: 文章标题
        content: 文章正文全文
        source_url: 可选，文章来源链接
    """
    rag = get_rag_service()
    return await rag.add_document(title, content, source_url)


@mcp.tool()
async def crawl_and_add(url: str) -> dict:
    """抓取网页文章并存入知识库：自动提取正文 + LLM 清洗格式化，返回文档信息。

    Args:
        url: 文章网页地址（微信公众号 / 新闻站点等）
    """
    # ===== 1. 抓取网页 =====
    # verify 按 .env 的 RAG_SSL_VERIFY 决定（本机网络 TLS 拦截默认跳过校验）
    async with httpx.AsyncClient(
        timeout=30, verify=get_ssl_verify()
    ) as client:
        resp = await client.get(url, headers=HEADERS, follow_redirects=True)
        resp.raise_for_status()
        title, raw = extract_article(resp.text)

    # ===== 2. 正文有效性检查（过短多半是反爬/验证页）=====
    if len(raw) < MIN_CONTENT_LEN:
        raise ValueError(
            f"正文过短（{len(raw)} 字，阈值 {MIN_CONTENT_LEN}），"
            f"可能被目标站点反爬拦截：{url}"
        )

    # ===== 3. LLM 清洗格式化（mock 模式自动降级用原文）=====
    cleaned = await clean_text(raw)

    # ===== 4. 入库（切片 → 向量化 → 落库）=====
    rag = get_rag_service()
    doc_id = await rag.add_document(
        title=title or url,  # 标题取不到就用 URL 兜底
        content=cleaned,
        source_url=url,
    )
    return {"doc_id": doc_id, "title": title or url, "chars": len(cleaned)}


if __name__ == "__main__":
    # streamable-http 传输模式：端点 http://localhost:<port>/mcp
    mcp.run(transport="streamable-http")
