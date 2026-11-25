from __future__ import annotations

from app.graph.state import AgentState
from app.services.llm import get_llm_provider


async def plan_topics(state: AgentState) -> dict:
    llm = get_llm_provider()
    topics = await llm.plan_topics(
        state["topic_direction"], state.get("target_audience", "skincare")
    )
    return {
        "generated_topics": topics,
        "status": "topics_generated",
    }
