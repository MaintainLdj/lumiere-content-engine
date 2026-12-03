from __future__ import annotations

from app.core.config import settings
from app.graph.state import AgentState
from app.services.llm import get_llm_provider
from app.services.rag import get_rag_service


async def plan_topics(state: AgentState) -> dict:
    llm = get_llm_provider()

    # ===== RAG：调 LLM 前先检索知识库，拿参考选题/好文章注入 prompt =====
    # 检索 query 用「内容方向 + 目标受众」，能同时命中选题题库与好文章标题
    references: list[str] = []
    if settings.RAG_ENABLED:
        try:
            rag = get_rag_service()
            query = f"{state['topic_direction']} {state.get('target_audience', '')}"
            references = await rag.search_texts(query)
        except Exception:
            # 检索失败不阻塞主流程：降级为无参考生成（表不存在/库为空/API 异常都会走到这）
            references = []

    # references 为空时传 None，prompt 与无 RAG 时完全一致
    topics = await llm.plan_topics(
        state["topic_direction"],
        state.get("target_audience", "skincare"),
        references=references or None,
    )
    return {
        "generated_topics": topics,
        "status": "topics_generated",
    }
