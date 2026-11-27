import { createContext, useContext } from "react";
import type { StoredTask } from "../types/workflow";

/**
 * TaskContext 维护「任务列表」和「当前选中任务」。
 * 任务列表用 localStorage 持久化 thread_id + 摘要，
 * 后端重启后 state 丢失，启动时拉 /state 失败的任务会被自动清理。
 */

export interface TaskContextValue {
  tasks: StoredTask[];
  currentTaskId: string | null;
  /** 选中某个任务 */
  selectTask: (threadId: string | null) => void;
  /** 新增任务到列表 */
  addTask: (task: StoredTask) => void;
  /** 更新任务摘要（状态、审稿次数等） */
  updateTask: (threadId: string, patch: Partial<StoredTask>) => void;
  /** 删除任务 */
  removeTask: (threadId: string) => void;
  /** 用一组任务替换整个列表（启动恢复用） */
  setTasks: (tasks: StoredTask[]) => void;
}

export const TaskContext = createContext<TaskContextValue | null>(null);

export function useTaskContext(): TaskContextValue {
  const ctx = useContext(TaskContext);
  if (!ctx) {
    throw new Error("useTaskContext 必须在 TaskProvider 内使用");
  }
  return ctx;
}
