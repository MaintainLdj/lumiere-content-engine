from __future__ import annotations

from app.core.config import settings
from app.graph.state import AgentState
from app.services.llm import get_llm_provider
from app.services.rag import get_rag_service


async def write_draft(state: AgentState) -> dict:
    llm = get_llm_provider()

    # ===== RAG：写文章前先检索知识库，拿范文片段注入 prompt =====
    # 检索 query 用「选题标题」，命中与选题相关的好文章正文
    references: list[str] = []
    if settings.RAG_ENABLED:
        try:
            rag = get_rag_service()
            references = await rag.search_texts(state["selected_topic"])
        except Exception:
            # 检索失败不阻塞主流程：降级为无参考写作
            references = []

    # references 为空时传 None，prompt 与无 RAG 时完全一致
    content = await llm.write_draft(
        state["selected_topic"],
        state.get("review_feedback", ""),
        references=references or None,
    )
    return {
        "article_content": content,
        # 写完后清空 review_feedback，进入新一轮审稿循环
        "review_feedback": "",
        "status": "draft_generated",
    }
