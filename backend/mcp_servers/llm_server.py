"""LLM MCP Server（端口 8002，配置项 MCP_LLM_PORT）。

暴露工具（业务级 3 个 + 通用级 2 个）：
- plan_topics        : 生成内容选题（美妆场景业务封装）
- write_article      : 生成美妆长文 markdown（业务封装）
- extract_visuals    : 从文章提炼视觉要点（业务封装）
- chat_completion    : 通用对话补全（多轮 messages，任意场景）
- structured_output  : 结构化输出（按 JSON Schema 返回 JSON）

业务级工具复用 app/services/llm/ 的 Provider 抽象（跟随 LLM_PROVIDER 配置）；
通用级工具走 mcp_servers/common.py 的 httpx 直调（双协议）。

启动：cd backend && .venv/bin/python -m mcp_servers.llm_server
"""

from __future__ import annotations

# 1. 最先导入公共层：模块加载时执行 load_dotenv，把 .env 注入进程环境
from mcp_servers import common as _common  # noqa: F401

# 2. 再导入 MCP SDK 与业务模块
from mcp.server.fastmcp import FastMCP
from typing import Any

from app.core.config import settings
from app.services.llm import get_llm_provider
from mcp_servers.common import chat_once, structured_once

# MCP Server 实例
mcp = FastMCP(
    name="llm-service",
    instructions=(
        "LLM 服务：提供美妆内容业务能力（选题/写文/提炼视觉要点）"
        "与通用能力（对话补全/结构化输出）。"
    ),
    port=settings.MCP_LLM_PORT,
)


@mcp.tool()
async def plan_topics(
    topic_direction: str, target_audience: str = "skincare", references: list[str] | None = None
) -> list[str]:
    """生成 3-5 个内容选题（美妆内容场景业务封装）。

    Args:
        topic_direction: 选题方向描述，如「秋冬季敏感肌修护」
        target_audience: 目标人群，默认护肤人群（skincare）
        references: 可选，知识库检索到的参考片段（RAG 增强用）
    """
    llm = get_llm_provider()
    return await llm.plan_topics(
        topic_direction, target_audience, references=references or None
    )


@mcp.tool()
async def write_article(
    topic: str, feedback: str = "", references: list[str] | None = None
) -> str:
    """根据选题写一篇美妆长文（markdown 格式）。

    Args:
        topic: 已确定的选题标题
        feedback: 可选，修改意见；传入时按意见重写文章
        references: 可选，知识库检索到的范文片段（借鉴角度但禁止抄袭）
    """
    llm = get_llm_provider()
    return await llm.write_draft(topic, review_feedback=feedback, references=references or None)


@mcp.tool()
async def extract_visuals(article_content: str) -> list[str]:
    """从文章正文提炼 3-5 个视觉要点（用于后续配图）。

    Args:
        article_content: 文章 markdown 正文
    """
    llm = get_llm_provider()
    return await llm.extract_visuals(article_content)


@mcp.tool()
async def chat_completion(messages: list[dict[str, str]], model: str = "") -> str:
    """通用对话补全：传入多轮消息，返回模型回复文本（任意场景可用）。

    Args:
        messages: 消息数组，元素形如 {"role": "system|user|assistant", "content": "..."}
        model: 可选，指定模型名；留空使用服务端默认模型
    """
    return await chat_once(messages, model=model)


@mcp.tool()
async def structured_output(
    messages: list[dict[str, str]], schema: dict[str, Any]
) -> Any:
    """结构化输出：按传入的 JSON Schema 约束模型返回 JSON，返回解析后的对象。

    Args:
        messages: 消息数组（同 chat_completion）
        schema: JSON Schema 描述期望的输出结构，
                如 {"type":"object","properties":{"title":{"type":"string"}},"required":["title"]}
    """
    return await structured_once(messages, schema)


if __name__ == "__main__":
    # streamable-http 传输模式：端点 http://localhost:<port>/mcp
    mcp.run(transport="streamable-http")
