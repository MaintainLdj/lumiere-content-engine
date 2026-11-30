"""火山引擎 Seedream 图片生成 Provider 实现。

用 OpenAI 兼容协议调用豆包图片生成 API。
文档：https://www.volcengine.com/docs/82379/1824121

由 .env 的 IMAGE_MODEL + IMAGE_API_KEY + IMAGE_BASE_URL 控制。
"""

from __future__ import annotations

import asyncio

from openai import AsyncOpenAI

from app.core.config import settings
from app.core.errors import translate_openai_error
from app.services.image.prompts import to_image_prompts


def _build_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=settings.IMAGE_API_KEY,
        base_url=settings.IMAGE_BASE_URL,
    )


class ArkImageProvider:
    """火山引擎 Seedream 图片生成实现。"""

    def __init__(self) -> None:
        self._client = _build_client()

    async def generate_image(self, prompt: str) -> str:
        """根据 prompt 调豆包 Seedream 生成一张图片，返回 URL。"""
        from app.services.image.prompts import to_image_prompt
        image_prompt = to_image_prompt(
            prompt) if not prompt.startswith("小红书竖图") else prompt

        try:
            resp = await self._client.images.generate(
                model=settings.IMAGE_MODEL,
                prompt=image_prompt,
                size=settings.IMAGE_SIZE,
                response_format="url",
                extra_body={
                    "output_format": settings.IMAGE_OUTPUT_FORMAT,
                    "watermark": settings.IMAGE_WATERMARK,
                },
            )
        except Exception as exc:
            raise translate_openai_error(exc, "生成图片") from exc
        return resp.data[0].url

    async def generate_images(self, prompts: list[str]) -> list[str]:
        """并行生成多张图片。

        prompts 可以是原始的视觉要点（中文描述），也可以是已经包装好的生图 prompt。
        这里统一转成生图 prompt 后并行调用。
        """
        image_prompts = to_image_prompts(prompts)
        # 并行调用，每张图豆包约 5-10 秒，5 张并行约 10 秒完成
        tasks = [self._generate_raw(p) for p in image_prompts]
        return await asyncio.gather(*tasks)

    async def _generate_raw(self, image_prompt: str) -> str:
        """内部方法：直接用已包装好的 prompt 调 API。"""
        try:
            resp = await self._client.images.generate(
                model=settings.IMAGE_MODEL,
                prompt=image_prompt,
                size=settings.IMAGE_SIZE,
                response_format="url",
                extra_body={
                    "output_format": settings.IMAGE_OUTPUT_FORMAT,
                    "watermark": settings.IMAGE_WATERMARK,
                },
            )
        except Exception as exc:
            raise translate_openai_error(exc, "生成图片") from exc
        return resp.data[0].url
