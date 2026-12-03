"""Image Provider 抽象基类。

所有图片生成实现（豆包/Mock）都要实现这个接口。
节点代码只依赖这个抽象，不依赖具体 SDK。
"""

from __future__ import annotations

from typing import Protocol


class ImageProvider(Protocol):
    """图片生成服务的统一接口。"""

    async def generate_image(
        self,
        prompt: str,
        size: str | None = None,
        style: str = "",
    ) -> str:
        """根据 prompt 生成一张图片，返回图片 URL。

        size  ：图片尺寸如 "1024x1024"；None 表示用服务端全局配置的默认尺寸
        style ：风格预设名（见 prompts.STYLE_PRESETS），""表示默认风格
        """
        ...

    async def generate_images(
        self,
        prompts: list[str],
        size: str | None = None,
        style: str = "",
    ) -> list[str]:
        """根据多个 prompt 并行生成多张图片，返回 URL 列表（参数含义同上）。"""
        ...
