import { useCallback, useEffect, useState } from "react";
import type { StoredTask } from "../types/workflow";
import { workflowApi } from "../api/client";

const STORAGE_KEY = "lumiere_tasks";

/** 从 localStorage 读任务列表 */
function loadTasks(): StoredTask[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed as StoredTask[];
  } catch {
    return [];
  }
}

/** 写入 localStorage */
function saveTasks(tasks: StoredTask[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks));
  } catch {
    // 容量满或隐私模式，忽略
  }
}

/**
 * 任务列表持久化 hook。
 * 启动时：从 localStorage 读出 thread_id 列表，
 *         并发拉 /state 拉最新状态——拉失败的任务自动清理（K5 决策）。
 */
export function useTaskList() {
  const [tasks, setTasksState] = useState<StoredTask[]>(() => loadTasks());
  const [currentTaskId, setCurrentTaskId] = useState<string | null>(null);
  const [hydrated, setHydrated] = useState(false);

  // 启动时拉取每个任务的最新状态（并发上限 5）
  useEffect(() => {
    const initial = loadTasks();
    if (initial.length === 0) {
      setHydrated(true);
      return;
    }

    let cancelled = false;
    const CONCURRENCY = 5;

    async function hydrate() {
      const valid: StoredTask[] = [];
      // 分批并发
      for (let i = 0; i < initial.length; i += CONCURRENCY) {
        if (cancelled) return;
        const batch = initial.slice(i, i + CONCURRENCY);
        const results = await Promise.allSettled(
          batch.map(async (t) => {
            const state = await workflowApi.getState(t.thread_id);
            return {
              ...t,
              status: state.values?.status || t.status,
              topic_direction: state.values?.topic_direction || t.topic_direction,
            } as StoredTask;
          })
        );
        results.forEach((r, idx) => {
          if (r.status === "fulfilled") {
            valid.push(r.value);
          }
          // rejected 的任务（后端重启/state 丢失）自动丢弃——K5 自动清理
        });
      }
      if (cancelled) return;
      setTasksState(valid);
      saveTasks(valid);
      // 如果有任务，默认选第一个待处理的
      const firstPending =
        valid.find((t) => t.status === "topics_generated" || t.status === "draft_generated") ||
        valid[0];
      if (firstPending) setCurrentTaskId(firstPending.thread_id);
      setHydrated(true);
    }

    hydrate();
    return () => {
      cancelled = true;
    };
  }, []);

  // tasks 变化时持久化
  useEffect(() => {
    if (hydrated) saveTasks(tasks);
  }, [tasks, hydrated]);

  const selectTask = useCallback((id: string | null) => setCurrentTaskId(id), []);
  const addTask = useCallback((task: StoredTask) => {
    setTasksState((prev) => [task, ...prev]);
  }, []);
  const updateTask = useCallback((threadId: string, patch: Partial<StoredTask>) => {
    setTasksState((prev) =>
      prev.map((t) => (t.thread_id === threadId ? { ...t, ...patch } : t))
    );
  }, []);
  const removeTask = useCallback((threadId: string) => {
    setTasksState((prev) => prev.filter((t) => t.thread_id !== threadId));
    setCurrentTaskId((cur) => (cur === threadId ? null : cur));
  }, []);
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
