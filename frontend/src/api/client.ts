import type {
  DeleteTaskResponse,
  ResumeRequest,
  ResumeResponse,
  StartResponse,
  StateResponse,
  TaskListResponse,
} from "../types/workflow";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

/** fetch 默认超时 180 秒，覆盖最长的图片生成（60-90s） */
const DEFAULT_TIMEOUT_MS = 180_000;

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
  /** 发起新任务 */
  start(topic_direction: string, target_audience = "skincare"): Promise<StartResponse> {
    return request<StartResponse>("/api/v1/workflow/start", {
      method: "POST",
      body: JSON.stringify({ topic_direction, target_audience }),
    });
  },

  /** 拉取任务当前状态 */
  getState(thread_id: string): Promise<StateResponse> {
    return request<StateResponse>(`/api/v1/workflow/state/${thread_id}`, {
      method: "GET",
    });
  },

  /** 回灌用户决策（选题/通过/驳回） */
  resume(thread_id: string, body: ResumeRequest): Promise<ResumeResponse> {
    return request<ResumeResponse>(`/api/v1/workflow/resume/${thread_id}`, {
      method: "POST",
      body: JSON.stringify(body),
    });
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
