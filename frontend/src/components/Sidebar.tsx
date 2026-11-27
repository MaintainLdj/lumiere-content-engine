import { useMemo } from "react";
import { STATUS_TO_GROUP, GROUP_LABELS } from "../types/workflow";
import type { StoredTask, TaskGroupKey } from "../types/workflow";
import { TaskListItem } from "./TaskListItem";

interface SidebarProps {
  tasks: StoredTask[];
  currentTaskId: string | null;
  invalidTaskIds: Set<string>;
  onSelect: (id: string) => void;
}

/** 分组顺序 */
const GROUP_ORDER: TaskGroupKey[] = [
  "pending_topic",
  "pending_review",
  "in_progress",
  "completed",
  "invalid",
];

export function Sidebar({ tasks, currentTaskId, invalidTaskIds, onSelect }: SidebarProps) {
  // 按分组归类
  const grouped = useMemo(() => {
    const map: Record<TaskGroupKey, StoredTask[]> = {
      pending_topic: [],
      pending_review: [],
      in_progress: [],
      completed: [],
      invalid: [],
    };
    for (const t of tasks) {
      const key = invalidTaskIds.has(t.thread_id)
        ? "invalid"
        : STATUS_TO_GROUP[t.status] || "in_progress";
      map[key].push(t);
    }
    // 每组内按创建时间倒序
    for (const k of Object.keys(map)) {
      map[k as TaskGroupKey].sort((a, b) => b.created_at - a.created_at);
    }
    return map;
  }, [tasks, invalidTaskIds]);

  return (
    <aside className="w-60 flex-shrink-0 bg-white border-r border-brand-border overflow-y-auto">
      <div className="p-3 space-y-4">
        {GROUP_ORDER.map((key) => {
          const items = grouped[key];
          if (items.length === 0) return null;
          const g = GROUP_LABELS[key];
          return (
            <div key={key}>
              <div className={`flex items-center gap-1.5 px-1 mb-1.5 text-xs font-medium ${g.color}`}>
                <span className={`w-1.5 h-1.5 rounded-full ${g.dot}`} />
                {g.label}
                <span className="text-brand-text-muted">({items.length})</span>
              </div>
              <div className="space-y-0.5">
                {items.map((t) => (
                  <TaskListItem
                    key={t.thread_id}
                    task={t}
                    isCurrent={t.thread_id === currentTaskId}
                    isInvalid={invalidTaskIds.has(t.thread_id)}
                    onClick={() => onSelect(t.thread_id)}
                  />
                ))}
              </div>
            </div>
          );
        })}

        {tasks.length === 0 && (
          <div className="text-center py-12 text-brand-text-muted text-sm">
            <div className="mb-2">📝</div>
            <div>暂无任务</div>
            <div className="text-xs mt-1">点击右上角「新建任务」开始</div>
          </div>
        )}
      </div>
    </aside>
  );
}
