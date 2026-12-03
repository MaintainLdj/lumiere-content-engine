"""OpenAI 兼容的 LLM Provider 实现。

火山引擎 Doubao、百炼 GLM、OpenAI、DeepSeek 等都提供 OpenAI 兼容接口，
可以用同一个 ChatOpenAI 客户端，只需切换 base_url / model / api_key。

由 .env 的 LLM_PROVIDER + LLM_MODEL + LLM_API_KEY + LLM_BASE_URL 控制。
"""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.core.errors import translate_openai_error
from app.services.llm.prompts import (
    extract_visuals_prompt,
    plan_topics_prompt,
    write_draft_prompt,
)


def _build_chat() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.LLM_MODEL,
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        temperature=0.7,
        max_tokens=4096,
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


class OpenAICompatibleProvider:
    """OpenAI 兼容 LLM 实现（火山/百炼/OpenAI/DeepSeek 通用）。"""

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
            raise translate_openai_error(exc, "生成选题") from exc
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
            raise translate_openai_error(exc, "撰写文章") from exc
        return resp.content

    async def extract_visuals(self, article_content: str) -> list[str]:
        messages = extract_visuals_prompt(article_content)
        try:
            resp = await self._chat.ainvoke(messages)
        except Exception as exc:
            raise translate_openai_error(exc, "提炼视觉要点") from exc
        return _extract_json_array(resp.content)
