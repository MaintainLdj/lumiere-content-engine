"""Anthropic 兼容的 LLM Provider 实现。

用于走 Anthropic 协议的模型服务（如百炼 token-plan 的 anthropic 兼容入口，
走 glm-5.x 系列）。底层用 langchain_anthropic.ChatAnthropic。

关键点：
1. base_url 末尾不要带 /v1（Anthropic SDK 会自动拼 /v1/messages）
2. glm-5.x 是推理模型，默认会返回 thinking block；这里通过 model_kwargs
   传 thinking={"type":"disabled"} 关闭推理，省 token、直接出答案。
3. max_tokens 给足（长文写作需要）。

由 .env 的 LLM_MODEL + LLM_API_KEY + LLM_BASE_URL 控制。
"""

from __future__ import annotations

import json
import re

from langchain_anthropic import ChatAnthropic

from app.core.config import settings
from app.core.errors import translate_anthropic_error
from app.services.llm.prompts import (
    extract_visuals_prompt,
    plan_topics_prompt,
    write_draft_prompt,
)


def _normalize_base_url(url: str) -> str:
    """Anthropic SDK 会自动在 base_url 后拼 /v1/messages，
    所以如果用户在 .env 里写成了 .../v1，这里要去掉末尾的 /v1，
    否则实际请求会变成 /v1/v1/messages 导致 404。
    """
    if url.endswith("/v1"):
        return url[:-3]
    return url


def _build_chat() -> ChatAnthropic:
    return ChatAnthropic(
        model=settings.LLM_MODEL,
        api_key=settings.LLM_API_KEY,
        base_url=_normalize_base_url(settings.LLM_BASE_URL),
        temperature=0.7,
        max_tokens=8192,
        # glm-5.x 是推理模型，关闭 thinking 省token、直接出答案
        thinking={"type": "disabled"},
    )


def _extract_json_array(text: str) -> list[str]:
    """从 LLM 输出里抽出一个 JSON 字符串数组。

    LLM 有时会带 ```json ``` 代码块或额外说明，这里容错处理。
    """
    # 先尝试找代码块里的 json
    m = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", text, re.DOTALL)
    if m:
        text = m.group(1)
    # 直接找第一个 [...]
    m = re.search(r"\[\s*\".*?\]\s*", text, re.DOTALL)
    if m:
        text = m.group(0)
    try:
        arr = json.loads(text)
        return [str(x) for x in arr]
    except Exception:
        # 实在解析失败，按行兜底
        return [line.strip().strip('"').strip("'") for line in text.split("\n") if line.strip()]


class AnthropicCompatibleProvider:
    """Anthropic 兼容 LLM 实现（百炼 token-plan / Claude 官方通用）。"""

    def __init__(self) -> None:
        self._chat = _build_chat()

    async def plan_topics(
        self,
        topic_direction: str,
        target_audience: str,
        references: list[str] | None = None,
    ) -> list[str]:
        # references 是 RAG 检索到的参考片段，透传给 prompt 组装函数
        messages = plan_topics_prompt(
            topic_direction, target_audience, references)
        try:
            resp = await self._chat.ainvoke(messages)
        except Exception as exc:
            raise translate_anthropic_error(exc, "生成选题") from exc
        return _extract_json_array(resp.content)

    async def write_draft(
        self,
        selected_topic: str,
        review_feedback: str = "",
        references: list[str] | None = None,
    ) -> str:
        # references 是 RAG 检索到的范文片段，透传给 prompt 组装函数
        messages = write_draft_prompt(
            selected_topic, review_feedback, references)
        try:
            resp = await self._chat.ainvoke(messages)
        except Exception as exc:
            raise translate_anthropic_error(exc, "撰写文章") from exc
        return resp.content

    async def extract_visuals(self, article_content: str) -> list[str]:
        messages = extract_visuals_prompt(article_content)
        try:
            resp = await self._chat.ainvoke(messages)
        except Exception as exc:
            raise translate_anthropic_error(exc, "提炼视觉要点") from exc
        return _extract_json_array(resp.content)
