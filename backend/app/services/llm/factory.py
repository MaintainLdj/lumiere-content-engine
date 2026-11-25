"""LLM Provider 工厂。

按 .env 的 LLM_PROVIDER 返回对应实现：
- mock      : MockLLMProvider（默认，无 API Key 时用）
- ark       : 火山引擎 Doubao（OpenAI 兼容）
- bailian   : 百炼 token-plan（Anthropic 兼容，走 glm-5.x 系列）
- anthropic : Anthropic 官方（Claude）
- openai    : OpenAI 官方
- deepseek  : DeepSeek

ark / openai / deepseek  → OpenAICompatibleProvider
bailian / anthropic      → AnthropicCompatibleProvider
"""

from __future__ import annotations

from functools import lru_cache

from app.core.config import settings
from app.services.llm.anthropic_provider import AnthropicCompatibleProvider
from app.services.llm.base import LLMProvider
from app.services.llm.mock_provider import MockLLMProvider
from app.services.llm.openai_provider import OpenAICompatibleProvider

# 走 OpenAI 兼容接口的 provider 名单
_OPENAI_COMPATIBLE = {"ark", "openai", "deepseek"}

# 走 Anthropic 兼容接口的 provider 名单
_ANTHROPIC_COMPATIBLE = {"bailian", "anthropic"}


def _check_config(provider: str) -> None:
    if not settings.LLM_API_KEY:
        raise ValueError(f"LLM_PROVIDER={provider} 需要在 .env 配置 LLM_API_KEY")
    if not settings.LLM_BASE_URL:
        raise ValueError(f"LLM_PROVIDER={provider} 需要在 .env 配置 LLM_BASE_URL")
    if not settings.LLM_MODEL:
        raise ValueError(f"LLM_PROVIDER={provider} 需要在 .env 配置 LLM_MODEL")


@lru_cache(maxsize=1)
def get_llm_provider() -> LLMProvider:
    """返回 LLM 实例（单例）。"""
    provider = settings.LLM_PROVIDER.lower()

    if provider == "mock":
        return MockLLMProvider()

    if provider in _OPENAI_COMPATIBLE:
        _check_config(provider)
        return OpenAICompatibleProvider()

    if provider in _ANTHROPIC_COMPATIBLE:
        _check_config(provider)
        return AnthropicCompatibleProvider()

    raise ValueError(
        f"未知 LLM_PROVIDER={provider}，支持: mock / ark / bailian / anthropic / openai / deepseek"
    )
