"""LLM Provider 抽象基类。

所有 LLM 实现（火山/百炼/Mock）都要实现这个接口。
节点代码只依赖这个抽象，不依赖具体 SDK。
"""

from __future__ import annotations

from typing import Protocol


class LLMProvider(Protocol):
    """LLM 服务的统一接口。"""

    async def plan_topics(
        self, topic_direction: str, target_audience: str
    ) -> list[str]:
        """根据方向和受众，生成 3-5 个选题。"""
        ...

    async def write_draft(
        self, selected_topic: str, review_feedback: str = ""
    ) -> str:
        """根据选题写美妆长文（markdown）。带 feedback 时按意见重写。"""
        ...

    async def extract_visuals(self, article_content: str) -> list[str]:
        """从文章提炼 3-5 个视觉要点卡片。"""
        ...
