from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from pydantic import BaseModel

from app.core.errors import WorkflowServiceError

router = APIRouter(prefix="/workflow", tags=["workflow"])


class StartRequest(BaseModel):
    topic_direction: str
    target_audience: str = "skincare"


class ResumeRequest(BaseModel):
    action: str  # select_topic | approve | reject
    data: str = ""


def _get_graph(request: Request) -> CompiledStateGraph:
    graph = getattr(request.app.state, "graph", None)
    if graph is None:
        raise HTTPException(status_code=500, detail="graph not initialized")
    return graph


def _config(thread_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id}}


def _extract_interrupt_info(snapshot) -> dict | None:
    """从 state snapshot 的中断任务里取出 interrupt() 的 payload。"""
    tasks = getattr(snapshot, "tasks", ()) or ()
    for task in tasks:
        interrupts = getattr(task, "interrupts", ()) or ()
        if interrupts:
            intr = interrupts[0]
            value = getattr(intr, "value", None)
            return value if isinstance(value, dict) else {"value": value}
    return None


@router.post("/start")
async def start(req: StartRequest, request: Request) -> dict:
    graph = _get_graph(request)
    thread_id = str(uuid.uuid4())
    config = _config(thread_id)

    # 运行直到第一个 interrupt()（human_selection 节点内部）
    try:
        await graph.ainvoke(
            {
                "topic_direction": req.topic_direction,
                "target_audience": req.target_audience,
                "review_feedback": "",
            },
            config=config,
        )
    except WorkflowServiceError as exc:
        raise HTTPException(status_code=502, detail=f"工作流执行失败：{exc.message}")
    except ValueError as exc:  # 工厂层配置缺失（没配 API Key 等）
        raise HTTPException(status_code=500, detail=str(exc))

    snapshot = await graph.aget_state(config)
    topics = snapshot.values.get("generated_topics", [])
    interrupt_info = _extract_interrupt_info(snapshot) or {
        "message": "请从以下选题中选择一个",
        "options": topics,
        "action_required": "select_topic",
    }

    return {
        "thread_id": thread_id,
        "status": snapshot.values.get("status", "topics_generated"),
        "generated_topics": topics,
        "message": "工作流已启动，请选择一个选题继续",
        "interrupt_info": interrupt_info,
    }


@router.get("/state/{thread_id}")
async def get_state(thread_id: str, request: Request) -> dict:
    graph = _get_graph(request)
    snapshot = await graph.aget_state(_config(thread_id))
    return {
        "values": snapshot.values,
        "next": list(snapshot.next),
        "interrupt_info": _extract_interrupt_info(snapshot),
    }


@router.get("/list")
async def list_tasks(request: Request, limit: int = 50) -> dict:
    """历史任务列表：从 Checkpointer 遍历快照，按 thread_id 去重取最新。

    数据源是数据库里的全部快照，换浏览器/清缓存都不丢。
    """
    graph = _get_graph(request)
    checkpointer = getattr(graph, "checkpointer", None)
    if checkpointer is None:
        raise HTTPException(status_code=500, detail="graph 未配置 checkpointer")

    # alist 按时间倒序遍历（跨线程）；每个任务可能有多个快照，扫描量给足冗余
    latest: dict[str, dict] = {}
    async for cp in checkpointer.alist(None, limit=limit * 20):
        tid = cp.config["configurable"]["thread_id"]
        if tid in latest:
            continue
        checkpoint = cp.checkpoint or {}
        values = checkpoint.get("channel_values") or {}
        status = values.get("status") or ""
        latest[tid] = {
            "thread_id": tid,
            "topic_direction": values.get("topic_direction") or "",
            "status": status,
            "is_completed": status == "completed",
            "updated_at": checkpoint.get("ts") or "",
        }
        if len(latest) >= limit:
            break

    tasks = sorted(latest.values(),
                   key=lambda t: t["updated_at"], reverse=True)
    return {"tasks": tasks}


@router.delete("/{thread_id}")
async def delete_task(thread_id: str, request: Request) -> dict:
    """删除任务：清除该 thread_id 的全部持久化状态。"""
    graph = _get_graph(request)
    checkpointer = getattr(graph, "checkpointer", None)
    if checkpointer is None:
        raise HTTPException(status_code=500, detail="graph 未配置 checkpointer")

    await checkpointer.adelete_thread(thread_id)
    return {"thread_id": thread_id, "deleted": True}


@router.post("/resume/{thread_id}")
async def resume(thread_id: str, req: ResumeRequest, request: Request) -> dict:
    graph = _get_graph(request)
    config = _config(thread_id)

    snapshot = await graph.aget_state(config)
    interrupt_info = _extract_interrupt_info(snapshot)
    if not interrupt_info:
        raise HTTPException(status_code=400, detail="当前没有等待处理的中断")

    action_required = interrupt_info.get("action_required")
    resume_value: Any

    if action_required == "select_topic":
        if req.action != "select_topic":
            raise HTTPException(
                status_code=400, detail="当前中断要求 action=select_topic")
        if not req.data:
            raise HTTPException(
                status_code=400, detail="select_topic 需要提供 data（选题）")
        resume_value = req.data  # human_selection 节点的 interrupt() 会收到这个值

    elif action_required == "review":
        if req.action == "approve":
            resume_value = {"status": "approve"}
        elif req.action == "reject":
            if not req.data:
                raise HTTPException(
                    status_code=400, detail="reject 需要提供修改意见 data")
            resume_value = {"status": "reject", "feedback": req.data}
        else:
            raise HTTPException(
                status_code=400, detail="当前中断要求 action=approve 或 reject")

    else:
        raise HTTPException(
            status_code=400, detail=f"未知中断 action_required={action_required}")

    # 用 Command(resume=...) 把用户决策回灌给 interrupt()
    try:
        async for _ in graph.astream(Command(resume=resume_value), config=config):
            pass
    except WorkflowServiceError as exc:
        raise HTTPException(status_code=502, detail=f"工作流执行失败：{exc.message}")
    except ValueError as exc:  # 工厂层配置缺失（没配 API Key 等）
        raise HTTPException(status_code=500, detail=str(exc))

    snapshot = await graph.aget_state(config)
    next_interrupt = _extract_interrupt_info(snapshot)
    status = snapshot.values.get("status", "")
    next_nodes = list(snapshot.next)
    is_completed = status == "completed" or not next_nodes

    return {
        "thread_id": thread_id,
        "status": status,
        "message": _status_message(status),
        "next_nodes": next_nodes,
        "is_completed": is_completed,
        "result": {
            "article_content": snapshot.values.get("article_content", ""),
            "visual_points": snapshot.values.get("visual_points", []),
            "image_urls": snapshot.values.get("image_urls", []),
        } if is_completed else None,
        "interrupt_info": next_interrupt,
    }


def _status_message(status: str) -> str:
    """根据当前状态返回提示语。"""
    return {
        "topics_generated": "选题已生成，请选择",
        "topic_selected": "选题已确认，正在生成文章",
        "draft_generated": "文章草稿已生成，请审核",
        "review_approved": "审核通过，正在生成图片",
        "review_rejected": "已驳回，正在重新生成文章",
        "visuals_extracted": "视觉要点已提炼，正在生成图片",
        "completed": "工作流已完成",
    }.get(status, "")
