"""Mock 图片实现（不调真实 API，返回占位符 URL）。

用于无 API Key 时本地跑通流程。实现 ImageProvider 接口。
"""

from __future__ import annotations

import uuid


class MockImageProvider:
    """Mock 实现，返回小红书竖图比例的占位符。"""

    async def generate_image(self, prompt: str) -> str:
        return f"https://placehold.co/1080x1350/png?text=Card_{uuid.uuid4().hex[:8]}"

    async def generate_images(self, prompts: list[str]) -> list[str]:
        return [
            f"https://placehold.co/1080x1350/png?text=Image_{i + 1}_{uuid.uuid4().hex[:8]}"
            for i in range(len(prompts))
        ]
