"""MCP Server 公共层。

三个 MCP Server（image/llm/rag）共享的基础能力：
- load_dotenv  : 启动时把 .env 注入进程环境变量（langsmith/langchain 读的是 os.environ，
                 pydantic-settings 只把 .env 填进 Settings 对象、不会写进程环境）
- chat_once    : 通用 LLM 对话补全（httpx 直调，双协议：Anthropic / OpenAI）
- structured_once : LLM 结构化输出（JSON Schema 约束 + 容错解析）

注意：本模块被 import 时就会执行 load_dotenv()，所以三个 server 入口文件
要「先 import 本模块，再 import 其他 app 模块」，保证环境变量最早注入。
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from dotenv import load_dotenv

# 必须在导入其他 app 模块（会间接导入 langchain）之前执行
load_dotenv()

import httpx  # noqa: E402  （load_dotenv 之后才导入，保证 env 已就绪）

from app.core.config import settings  # noqa: E402
from app.services.rag.net import get_ssl_verify  # noqa: E402


async def _post_llm(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    verify: Any,
) -> dict[str, Any]:
    """发送 LLM 请求，遇 429 限流自动等待重试（最多重试 2 次：30s/60s）。"""
    for attempt in range(3):
        async with httpx.AsyncClient(timeout=120, verify=verify) as client:
            resp = await client.post(url, json=payload, headers=headers)
        # 429 限流：等待后重试（间隔递增 30s → 60s）
        if resp.status_code == 429 and attempt < 2:
            wait_seconds = 30 * (attempt + 1)
            await asyncio.sleep(wait_seconds)
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError("LLM 请求重试耗尽")  # 理论上不会到这（循环内要么 return 要么 raise）


async def chat_once(messages: list[dict[str, str]], model: str = "") -> str:
    """通用 LLM 对话补全（多轮），返回 assistant 回复文本。

    messages : [{"role": "system|user|assistant", "content": "..."}]
    model    : 模型名；空串用 .env 的 LLM_MODEL 默认值

    按协议分两条路：
    - bailian/anthropic 走 Anthropic messages 协议（token-plan 兼容端点）
    - 其他走 OpenAI chat/completions 协议（deepseek 等）
    mock 模式没有真实 HTTP 接口，直接报错提示。
    """
    provider = settings.LLM_PROVIDER.lower()
    if provider == "mock":
        raise ValueError(
            "当前 LLM_PROVIDER=mock（无真实模型），chat_completion 不可用；"
            "请在 .env 切换为真实 LLM 后重试"
        )

    model_name = model or settings.LLM_MODEL
    verify = get_ssl_verify()  # 本机网络 TLS 拦截，默认跳过证书校验

    if provider in ("bailian", "anthropic"):
        # ===== Anthropic messages 协议 =====
        base = settings.LLM_BASE_URL.rstrip("/")
        if not base.endswith("/v1"):
            base += "/v1"
        url = f"{base}/messages"
        # Anthropic 协议 system 是顶层字段，需从 messages 里拆出来
        system_text = "\n".join(
            m["content"] for m in messages if m["role"] == "system"
        )
        chat_msgs = [m for m in messages if m["role"] != "system"]
        payload: dict[str, Any] = {
            "model": model_name,
            "max_tokens": 8192,
            # 关闭思考模式：直接返回正文，避免 thinking 块干扰解析
            "thinking": {"type": "disabled"},
            "messages": chat_msgs,
        }
        if system_text:
            payload["system"] = system_text
        headers = {
            "x-api-key": settings.LLM_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
    else:
        # ===== OpenAI chat/completions 协议 =====
        url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
        payload = {"model": model_name, "messages": messages}
        headers = {
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
            "content-type": "application/json",
        }

    # 请求发送（内置 429 限流重试）
    data = await _post_llm(url, payload, headers, verify)

    # 按协议提取回复正文
    if provider in ("bailian", "anthropic"):
        parts = [
            b.get("text", "")
            for b in data.get("content", [])
            if b.get("type") == "text"
        ]
        return "".join(parts)
    return data["choices"][0]["message"]["content"] or ""


def extract_json(text: str) -> Any:
    """从 LLM 回复文本中提取第一个合法 JSON（容错处理）。

    兼容两种情况：纯 JSON 文本、包在 ```json ... ``` 代码块里的 JSON。
    解析失败时按「首个 { 或 [ 到最后一个 } 或 ]」截取再试一次。
    """
    # 1. 优先提取代码块内容
    m = re.search(r"```(?:json)?\s*(.+?)```", text, re.DOTALL)
    if m:
        text = m.group(1)

    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # 2. 截取首尾大括号/中括号之间的内容再解析
        starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
        if not starts:
            raise
        start = min(starts)
        end = max(text.rfind("}"), text.rfind("]"))
        return json.loads(text[start:end + 1])


async def structured_once(
    messages: list[dict[str, str]], schema: dict[str, Any]
) -> Any:
    """LLM 结构化输出：注入 JSON Schema 约束 → 调模型 → 解析校验。

    schema  : JSON Schema 描述（原样注入 prompt 作为输出格式约束）
    return  : 解析后的 Python 对象（dict 或 list，取决于 schema）
    """
    schema_text = json.dumps(schema, ensure_ascii=False, indent=2)
    # 在最后一条消息的末尾追加输出格式硬约束
    constraint = (
        "\n\n输出要求：严格按下面的 JSON Schema 返回一个 JSON，"
        "以纯文本输出，禁止任何解释、markdown 代码块或其他内容。\n"
        f"JSON Schema:\n{schema_text}"
    )
    msgs = list(messages)
    msgs[-1] = {**msgs[-1], "content": msgs[-1]["content"] + constraint}

    raw = await chat_once(msgs)
    return extract_json(raw)
