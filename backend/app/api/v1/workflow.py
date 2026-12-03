from __future__ import annotations

import json
import uuid
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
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


def format_sse_event(event_type: str, data: Any) -> str:
    """将事件格式化为 SSE 标准格式："data: {json}\\n\\n"。"""
    payload = {"type": event_type, "data": data}
    return f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\\n\\n"


def _sse_headers() -> dict[str, str]:
    """SSE 流式响应的通用响应头。"""
    return {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        # 禁用 Nginx 反向代理的响应缓冲，保证 token 实时到达前端
        "X-Accel-Buffering": "no",
    }


def _token_content(msg_chunk: Any) -> str:
    """从 AIMessageChunk 提取文本（兼容多模态 content list）。"""
    content = getattr(msg_chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
            elif isinstance(item, str):
                parts.append(item)
        return "".join(parts)
    return ""


def _result_of(snapshot) -> dict | None:
    """工作流完成时整理结果对象，未完成返回 None。"""
    values = snapshot.values or {}
    if values.get("status") != "completed":
        return None
    return {
        "article_content": values.get("article_content", ""),
        "visual_points": values.get("visual_points", []),
        "image_urls": values.get("image_urls", []),
    }


async def _stream_graph_events(
    graph: CompiledStateGraph,
    graph_input: Any,
    config: dict[str, Any],
    thread_id: str,
) -> AsyncGenerator[str, None]:
    """核心流式封装：多模式 astream → SSE 事件序列。

    - messages 模式：LLM token 级流（LangChain 对 ainvoke 自动转流式，
      节点代码无需改造）
    - updates 模式：节点级更新与 __interrupt__ 中断事件
    流式只是消费方式不同，checkpointer 存储的数据结构不受影响。
    """
    yield format_sse_event("init", {"thread_id": thread_id})
    try:
        async for mode, chunk in graph.astream(
            graph_input, config, stream_mode=["messages", "updates"]
        ):
            if mode == "messages":
                msg_chunk, metadata = chunk
                node = (metadata or {}).get("langgraph_node", "")
                content = _token_content(msg_chunk)
                if content:
                    yield format_sse_event(
                        "token", {"node": node, "content": content}
                    )
            else:  # updates
                for node_name, update in chunk.items():
                    if node_name == "__interrupt__":
                        for intr in update:
                            value = getattr(intr, "value", None)
                            interrupt_info = (
                                value if isinstance(value, dict) else {
                                    "value": value}
                            )
                            yield format_sse_event(
                                "interrupt", {"interrupt_info": interrupt_info}
                            )
                    elif isinstance(update, dict):
                        yield format_sse_event(
                            "node_update",
                            {"node": node_name,
                                "status": update.get("status", "")},
                        )
                    else:
                        yield format_sse_event(
                            "node_update", {"node": node_name, "status": ""}
                        )

        # 流正常结束：读最终快照，发 done 收尾（前端以 done 为准切换 UI）
        snapshot = await graph.aget_state(config)
        values = snapshot.values or {}
        status = values.get("status", "")
        next_nodes = list(snapshot.next)
        yield format_sse_event(
            "done",
            {
                "thread_id": thread_id,
                "status": status,
                "message": _status_message(status),
                "is_completed": status == "completed" or not next_nodes,
                "next_nodes": next_nodes,
                "result": _result_of(snapshot),
                "interrupt_info": _extract_interrupt_info(snapshot),
                "values": {
                    "generated_topics": values.get("generated_topics", []),
                    "article_content": values.get("article_content", ""),
                    "visual_points": values.get("visual_points", []),
                    "image_urls": values.get("image_urls", []),
                },
            },
        )
    except WorkflowServiceError as exc:
        yield format_sse_event("error", {"message": f"工作流执行失败：{exc.message}"})
    except ValueError as exc:  # 工厂层配置缺失（没配 API Key 等）
        yield format_sse_event("error", {"message": str(exc)})
    except Exception as exc:  # 其余异常统一转 SSE error 事件（流已 200，无法再改状态码）
        yield format_sse_event("error", {"message": f"工作流执行异常：{exc}"})


@router.post("/stream/start")
async def stream_start(req: StartRequest, request: Request) -> StreamingResponse:
    """流式启动工作流：SSE 实时推送选题生成的 token 与节点进度。"""
    graph = _get_graph(request)
    thread_id = str(uuid.uuid4())
    config = _config(thread_id)
    graph_input = {
        "topic_direction": req.topic_direction,
        "target_audience": req.target_audience,
        "review_feedback": "",
    }
    return StreamingResponse(
        _stream_graph_events(graph, graph_input, config, thread_id),
        media_type="text/event-stream",
        headers=_sse_headers(),
    )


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


def _build_resume_value(interrupt_info: dict, req: ResumeRequest) -> Any:
    """按中断类型校验请求参数，整理出回灌给 interrupt() 的值。"""
    action_required = interrupt_info.get("action_required")

    if action_required == "select_topic":
        if req.action != "select_topic":
            raise HTTPException(
                status_code=400, detail="当前中断要求 action=select_topic")
        if not req.data:
            raise HTTPException(
                status_code=400, detail="select_topic 需要提供 data（选题）")
        return req.data  # human_selection 节点的 interrupt() 会收到这个值

    if action_required == "review":
        if req.action == "approve":
            return {"status": "approve"}
        if req.action == "reject":
            if not req.data:
                raise HTTPException(
                    status_code=400, detail="reject 需要提供修改意见 data")
            return {"status": "reject", "feedback": req.data}
        raise HTTPException(
            status_code=400, detail="当前中断要求 action=approve 或 reject")

    raise HTTPException(
        status_code=400, detail=f"未知中断 action_required={action_required}")


@router.post("/stream/resume/{thread_id}")
async def stream_resume(
    thread_id: str, req: ResumeRequest, request: Request
) -> StreamingResponse:
    """流式恢复工作流：SSE 实时推送文章 token、节点进度与最终结果。"""
    graph = _get_graph(request)
    config = _config(thread_id)

    # 参数校验在开流前完成，非法请求仍以普通 HTTP 错误返回
    snapshot = await graph.aget_state(config)
    interrupt_info = _extract_interrupt_info(snapshot)
    if not interrupt_info:
        raise HTTPException(status_code=400, detail="当前没有等待处理的中断")
    resume_value = _build_resume_value(interrupt_info, req)

    return StreamingResponse(
        _stream_graph_events(
            graph, Command(resume=resume_value), config, thread_id
        ),
        media_type="text/event-stream",
        headers=_sse_headers(),
    )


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
