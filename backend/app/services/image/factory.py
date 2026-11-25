"""Image Provider 工厂。

按 .env 的 IMAGE_PROVIDER 返回对应实现：
- mock : MockImageProvider（默认，无 API Key 时用）
- ark  : 火山引擎 Seedream（OpenAI 兼容，doubao-seedream-5-0-flash）

切换图片模型只需改 .env，节点代码不动。
"""

from __future__ import annotations

from functools import lru_cache

from app.core.config import settings
from app.services.image.ark_provider import ArkImageProvider
from app.services.image.base import ImageProvider
from app.services.image.mock_provider import MockImageProvider


def _check_config(provider: str) -> None:
    if not settings.IMAGE_API_KEY:
        raise ValueError(f"IMAGE_PROVIDER={provider} 需要在 .env 配置 IMAGE_API_KEY")
    if not settings.IMAGE_BASE_URL:
        raise ValueError(f"IMAGE_PROVIDER={provider} 需要在 .env 配置 IMAGE_BASE_URL")
    if not settings.IMAGE_MODEL:
        raise ValueError(f"IMAGE_PROVIDER={provider} 需要在 .env 配置 IMAGE_MODEL")


@lru_cache(maxsize=1)
def get_image_provider() -> ImageProvider:
    """返回图片生成实例（单例）。"""
    provider = settings.IMAGE_PROVIDER.lower()

    if provider == "mock":
        return MockImageProvider()

    if provider == "ark":
        _check_config(provider)
        return ArkImageProvider()

    raise ValueError(
        f"未知 IMAGE_PROVIDER={provider}，支持: mock / ark"
    )
