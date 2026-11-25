"""人工介入节点：调用 LangGraph 1.0 的 interrupt() 函数式中断。

每个 human 节点把要暴露给前端的 interrupt_info（options / action_required 等）
通过 interrupt() 作为 payload 传出来。API 层从 state snapshot 的中断任务里
读取这个 payload，不再手动构造。
"""

from __future__ import annotations

from langgraph.types import interrupt

from app.graph.state import AgentState


async def human_selection(state: AgentState) -> dict:
    """选题中断点：把候选选题作为 interrupt 的 payload 暴露给前端。"""
    topics = state.get("generated_topics", [])
    interrupt_info = {
        "message": "请从以下选题中选择一个",
        "options": topics,
        "action_required": "select_topic",
    }
    # interrupt() 会暂停工作流，等待 API 层用 Command(resume=...) 注入用户的选择
    selected: str = interrupt(interrupt_info)
    return {
        "selected_topic": selected,
        "interrupt_info": {},
        "status": "topic_selected",
    }


async def human_review(state: AgentState) -> dict:
    """审稿中断点：把草稿和审核动作要求作为 interrupt 的 payload。"""
    draft = state.get("article_content", "")
    interrupt_info = {
        "message": "请审核以下草稿，选择通过或驳回",
        "draft": draft,
        "options": ["approve", "reject"],
        "action_required": "review",
    }
    # 用户通过 API 回灌的结果（dict: {"status": "approve"} 或 {"status": "reject", "feedback": "..."}）
    decision: dict = interrupt(interrupt_info)
    action = decision.get("status", "")
    if action == "approve":
        return {
            "review_feedback": "APPROVE",
            "interrupt_info": {},
            "status": "review_approved",
        }
    feedback = decision.get("feedback", "")
    return {
        "review_feedback": feedback,
        "interrupt_info": {},
        "status": "review_rejected",
    }
