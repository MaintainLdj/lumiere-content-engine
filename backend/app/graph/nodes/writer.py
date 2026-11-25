from __future__ import annotations

from app.graph.state import AgentState
from app.services.llm import get_llm_provider


async def write_draft(state: AgentState) -> dict:
    llm = get_llm_provider()
    content = await llm.write_draft(
        state["selected_topic"], state.get("review_feedback", "")
    )
    return {
        "article_content": content,
        # 写完后清空 review_feedback，进入新一轮审稿循环
        "review_feedback": "",
        "status": "draft_generated",
    }
