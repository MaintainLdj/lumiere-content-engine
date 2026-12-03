import type {
  DeleteTaskResponse,
  ResumeRequest,
  StateResponse,
  StreamEvent,
  TaskListResponse,
} from "../types/workflow";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

/** fetch 默认超时 180 秒，覆盖最长的图片生成（60-90s） */
const DEFAULT_TIMEOUT_MS = 180_000;

/** SSE 事件回调：收到后端一条事件就调一次 */
export type StreamEventHandler = (event: StreamEvent) => void;

/**
 * 带超时的 fetch 封装。
 * AbortController 在超时后 abort，前端 UI 解除阻塞；
 * 注意：abort 不会取消后端的 astream 协程（FastAPI 不感知客户端断开），
 * 这是后端的事，前端只要保证 UI 不卡死。
 */
async function fetchWithTimeout(
  url: string,
  options: RequestInit = {},
  timeoutMs = DEFAULT_TIMEOUT_MS
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const resp = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: { "Content-Type": "application/json", ...options.headers },
    });
    return resp;
  } finally {
    clearTimeout(timer);
  }
}

/**
 * 解析单条 SSE 消息（可能多行 data:），返回 StreamEvent 或 null。
 * 多行 data: 按标准 SSE 语义用换行拼接后再 JSON.parse。
 */
function parseSSEMessage(message: string): StreamEvent | null {
  const dataLines = message
    .split("\n")
    .filter((line) => line.startsWith("data: "))
    .map((line) => line.slice(6));
  if (dataLines.length === 0) return null;
  try {
    return JSON.parse(dataLines.join("\n")) as StreamEvent;
  } catch {
    return null; // 非法 JSON 丢弃，不让坏帧打断整条流
  }
}

/**
 * 消费 SSE 响应流，逐事件回调 onEvent。
 * POST 请求无法用 EventSource，必须手动读 ReadableStream：
 * - TextDecoder(stream:true) 处理跨 chunk 的不完整多字节字符
 * - 按 \n\n 分割消息，最后一段可能不完整，留在 buffer 下一轮拼接
 */
async function consumeSSE(
  resp: Response,
  onEvent: StreamEventHandler
): Promise<void> {
  if (!resp.ok) {
    // 开流前的 HTTP 错误（如 resume 参数校验 400）
    let detail = `${resp.status} ${resp.statusText}`;
    try {
      const body = await resp.json();
      if (body.detail) detail = body.detail;
    } catch {
      // 非 JSON 错误体，用默认 status text
    }
    throw new Error(detail);
  }
  if (!resp.body) {
    throw new Error("响应不含可读流");
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (; ;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const messages = buffer.split("\n\n");
      buffer = messages.pop() || ""; // 保留不完整的消息
      for (const message of messages) {
        const event = parseSSEMessage(message);
        if (event) onEvent(event);
      }
    }
    // 流结束后处理残留的最后一条消息
    const tail = parseSSEMessage(buffer);
    if (tail) onEvent(tail);
  } finally {
    reader.releaseLock();
  }
}

/** 统一的 JSON 请求 + 错误处理 */
async function request<T>(
  path: string,
  options: RequestInit = {},
  timeoutMs?: number
): Promise<T> {
  const resp = await fetchWithTimeout(`${API_BASE}${path}`, options, timeoutMs);
  if (!resp.ok) {
    let detail = `${resp.status} ${resp.statusText}`;
    try {
      const body = await resp.json();
      if (body.detail) detail = body.detail;
    } catch {
      // 非 JSON 错误体，用默认 status text
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const workflowApi = {
  /**
   * 流式发起新任务（SSE）。
   * 注意：不用 fetchWithTimeout（180s 超时会招断长流），
   * 流的生命周期由 done/error 事件与异常抛出自然终止。
   */
  async streamStart(
    topic_direction: string,
    target_audience: string,
    onEvent: StreamEventHandler
  ): Promise<void> {
    const resp = await fetch(`${API_BASE}/api/v1/workflow/stream/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic_direction, target_audience }),
    });
    await consumeSSE(resp, onEvent);
  },

  /** 拉取任务当前状态 */
  getState(thread_id: string): Promise<StateResponse> {
    return request<StateResponse>(`/api/v1/workflow/state/${thread_id}`, {
      method: "GET",
    });
  },

  /** 流式恢复工作流（SSE）：选题/审核后继续，事件逐条回调 */
  async streamResume(
    thread_id: string,
    body: ResumeRequest,
    onEvent: StreamEventHandler
  ): Promise<void> {
    const resp = await fetch(
      `${API_BASE}/api/v1/workflow/stream/resume/${thread_id}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    );
    await consumeSSE(resp, onEvent);
  },

  /** 历史任务列表（后端数据库，按更新时间倒序） */
  listTasks(limit = 50): Promise<TaskListResponse> {
    return request<TaskListResponse>(`/api/v1/workflow/list?limit=${limit}`, {
      method: "GET",
    });
  },

  /** 删除任务（清除后端持久化状态） */
  deleteTask(thread_id: string): Promise<DeleteTaskResponse> {
    return request<DeleteTaskResponse>(`/api/v1/workflow/${thread_id}`, {
      method: "DELETE",
    });
  },
};
