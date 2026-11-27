import { useMutation } from "@tanstack/react-query";
import { workflowApi } from "../api/client";
import { useTaskContext } from "../store/TaskContext";
import type { ResumeAction, StoredTask } from "../types/workflow";

/**
 * 工作流 mutation 封装。
 * 每个 mutation 在成功后会自动更新 TaskContext 里的任务摘要，
 * 并把当前选中任务切到对应工作区（让 UI 立刻反映状态变化）。
 */
export function useStartWorkflow() {
  const { addTask, selectTask } = useTaskContext();

  return useMutation({
    mutationFn: ({
      topic_direction,
      target_audience,
    }: {
      topic_direction: string;
      target_audience?: string;
    }) => workflowApi.start(topic_direction, target_audience),

    onSuccess: (data, vars) => {
      const task: StoredTask = {
        thread_id: data.thread_id,
        topic_direction: vars.topic_direction,
        status: data.status,
        created_at: Date.now(),
        review_count: 0,
      };
      addTask(task);
      selectTask(data.thread_id);
    },
  });
}

export function useResumeWorkflow(threadId: string | null) {
  const { updateTask } = useTaskContext();

  return useMutation({
    mutationFn: async ({
      action,
      data,
    }: {
      action: ResumeAction;
      data?: string;
    }) => {
      if (!threadId) throw new Error("未选中任务");
      const resp = await workflowApi.resume(threadId, { action, data });
      return resp;
    },

    // 成功后更新任务状态摘要（review_count 的累加由 useIncrementReviewCount 在调用侧处理）
    onSuccess: (resp) => {
      updateTask(threadId, { status: resp.status });
    },
  });
}

/**
 * 专门用于 reject 时累加 review_count 的辅助 hook。
 * 因为 useMutation 的 onSuccess 里拿不到当前 task，单独提供一个。
 */
export function useIncrementReviewCount() {
  const { tasks, updateTask } = useTaskContext();
  return (threadId: string) => {
    const task = tasks.find((t) => t.thread_id === threadId);
    if (task) {
      updateTask(threadId, { review_count: task.review_count + 1 });
    }
  };
}
