import { STATUS_TO_GROUP, GROUP_LABELS, STATUS_LABELS } from "../types/workflow";
import type { StoredTask } from "../types/workflow";
import { relativeTime, truncate } from "../utils/time";

interface TaskListItemProps {
  task: StoredTask;
  isCurrent: boolean;
  isInvalid?: boolean;
  onClick: () => void;
}

export function TaskListItem({ task, isCurrent, isInvalid, onClick }: TaskListItemProps) {
  const groupKey = isInvalid ? "invalid" : STATUS_TO_GROUP[task.status] || "in_progress";
  const group = GROUP_LABELS[groupKey];
  const statusLabel = isInvalid ? "已失效" : STATUS_LABELS[task.status] || task.status;

  return (
    <button
      onClick={onClick}
      className={`w-full text-left px-3 py-2.5 rounded-btn transition-colors border-l-2
        ${
          isCurrent
            ? "bg-brand-primary-light border-brand-primary"
            : "bg-transparent border-transparent hover:bg-brand-bg"
        }
        ${isInvalid ? "opacity-50" : ""}`}
    >
      <div className="flex items-start justify-between gap-2 mb-1">
        <div className="flex-1 min-w-0">
          <div className="text-sm font-medium text-brand-text truncate">
            {truncate(task.topic_direction || "未命名任务", 22)}
          </div>
        </div>
        <span className={`inline-flex items-center gap-1 text-xs ${group.color} flex-shrink-0`}>
          <span className={`w-1.5 h-1.5 rounded-full ${group.dot}`} />
          {statusLabel}
        </span>
      </div>
      <div className="text-xs text-brand-text-muted flex items-center gap-2">
        <span>{relativeTime(task.created_at)}</span>
        {task.review_count > 0 && (
          <span className="text-brand-warning">· 第 {task.review_count + 1} 版</span>
        )}
      </div>
    </button>
  );
}
