import { useCallback, useEffect, useState } from "react";
import type { StoredTask, TaskSummary } from "../types/workflow";
import { workflowApi } from "../api/client";

const CURRENT_KEY = "lumiere_current_task";

/** 从 localStorage 读上次选中的任务 */
function loadCurrentId(): string | null {
  try {
    return localStorage.getItem(CURRENT_KEY);
  } catch {
    return null;
  }
}

/** 保存当前选中任务到 localStorage */
function saveCurrentId(id: string | null): void {
  try {
    if (id) {
      localStorage.setItem(CURRENT_KEY, id);
    } else {
      localStorage.removeItem(CURRENT_KEY);
    }
  } catch {
    // 隐私模式等场景，忽略
  }
}

/** 把后端返回的任务摘要转成本地 StoredTask 结构 */
function toStoredTask(t: TaskSummary): StoredTask {
  return {
    thread_id: t.thread_id,
    topic_direction: t.topic_direction,
    status: t.status,
    created_at: Date.parse(t.updated_at) || Date.now(),
    review_count: 0,
  };
}

/**
 * 任务列表 hook（数据库版）。
 *
 * 启动时调 GET /workflow/list 从后端拉全部历史任务（含状态摘要），
 * 换浏览器/清缓存列表不丢；localStorage 仅保存「当前选中的 thread_id」。
 * 点击历史任务 → selectTask → MainWorkspace 调 /state 恢复详情，
 * 有中断点的任务可继续 resume。
 */
export function useTaskList() {
  const [tasks, setTasksState] = useState<StoredTask[]>([]);
  const [currentTaskId, setCurrentTaskIdState] = useState<string | null>(() =>
    loadCurrentId()
  );
  const [hydrated, setHydrated] = useState(false);

  // 选中任务并记录到 localStorage
  const setCurrentTaskId = useCallback((id: string | null) => {
    setCurrentTaskIdState(id);
    saveCurrentId(id);
  }, []);

  // 启动时从数据库拉历史任务列表
  useEffect(() => {
    let cancelled = false;

    async function hydrate() {
      try {
        const resp = await workflowApi.listTasks();
        if (cancelled) return;
        const list = resp.tasks.map(toStoredTask);
        setTasksState(list);

        // 恢复上次选中的任务；不在列表里则选第一个
        const savedId = loadCurrentId();
        if (savedId && list.some((t) => t.thread_id === savedId)) {
          setCurrentTaskId(savedId);
        } else {
          setCurrentTaskId(list[0]?.thread_id ?? null);
        }
      } catch {
        // 后端不可达时保持空列表，页面仍可新建任务
        if (!cancelled) setTasksState([]);
      } finally {
        if (!cancelled) setHydrated(true);
      }
    }

    hydrate();
    return () => {
      cancelled = true;
    };
  }, [setCurrentTaskId]);

  const selectTask = useCallback(
    (id: string | null) => setCurrentTaskId(id),
    [setCurrentTaskId]
  );

  const addTask = useCallback((task: StoredTask) => {
    // 新任务插入到最前（去重，避免 hydrate 后重复）
    setTasksState((prev) => [
      task,
      ...prev.filter((t) => t.thread_id !== task.thread_id),
    ]);
  }, []);

  const updateTask = useCallback(
    (threadId: string, patch: Partial<StoredTask>) => {
      setTasksState((prev) =>
        prev.map((t) => (t.thread_id === threadId ? { ...t, ...patch } : t))
      );
    },
    []
  );

  const removeTask = useCallback(
    async (threadId: string) => {
      setTasksState((prev) => prev.filter((t) => t.thread_id !== threadId));
      setCurrentTaskIdState((cur) => (cur === threadId ? null : cur));
      if (threadId === loadCurrentId()) saveCurrentId(null);
      // 清除后端持久化状态；失败不阻断本地清理（下次拉列表会修正）
      try {
        await workflowApi.deleteTask(threadId);
      } catch {
        // 忽略
      }
    },
    []
  );

  const setTasks = useCallback((next: StoredTask[]) => setTasksState(next), []);

  return {
    tasks,
    currentTaskId,
    hydrated,
    selectTask,
    addTask,
    updateTask,
    removeTask,
    setTasks,
  };
}
