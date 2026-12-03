import { useQuery } from "@tanstack/react-query";
import { workflowApi } from "../../api/client";
import { useTaskContext } from "../../store/TaskContext";
import { useResumeWorkflow, useIncrementReviewCount } from "../../hooks/useWorkflowMutation";
import { TopicSelector } from "./TopicSelector";
import { DraftReviewer } from "./DraftReviewer";
import { ResultViewer } from "./ResultViewer";
import { LoadingWorkspace } from "./LoadingWorkspace";
import { StreamingWorkspace } from "./StreamingWorkspace";
import { STATUS_TO_GROUP } from "../../types/workflow";

/**
 * 主工作区：根据当前任务的状态切换显示对应组件。
 *
 * 状态判断逻辑（来自 builder check S7）：
 * - /state 拉到的 status 只有四种有意义：topics_generated / draft_generated / completed / 空(失效)
 * - 中间态（topic_selected/review_approved 等）不会从 /state 观察到，只在前端 mutation pending 时出现
 * - LoadingWorkspace 由 mutation pending 驱动
 */
export function MainWorkspace() {
  const { tasks, currentTaskId, removeTask, updateTask } = useTaskContext();
  const task = tasks.find((t) => t.thread_id === currentTaskId);

  // 拉当前任务的最新 state（每 10 秒轮询一次，仅在非 pending 时拉）
  const { data: stateResp, isError: stateError } = useQuery({
    queryKey: ["task-state", currentTaskId],
    queryFn: () => workflowApi.getState(currentTaskId!),
    enabled: !!currentTaskId,
    refetchInterval: 10_000,
    retry: 1,
  });

  const resumeMutation = useResumeWorkflow(currentTaskId);
  const incrementReview = useIncrementReviewCount();

  if (!task) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-center p-8">
        <div className="text-5xl mb-4">🌸</div>
        <h2 className="text-lg font-medium text-brand-text mb-2">欢迎使用 Lumiere 内容引擎</h2>
        <p className="text-sm text-brand-text-muted">
          点击右上角「新建任务」开始生成小红书内容
        </p>
      </div>
    );
  }

  // state 拉取失败 = 任务失效
  if (stateError) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-center p-8">
        <div className="text-4xl mb-3">⚠️</div>
        <h2 className="text-base font-medium text-brand-text mb-1">任务已失效</h2>
        <p className="text-sm text-brand-text-muted mb-4">
          后端可能已重启，该任务的状态数据已丢失
        </p>
        <button
          onClick={() => removeTask(task.thread_id)}
          className="btn-secondary"
        >
          从列表移除
        </button>
      </div>
    );
  }

  if (!stateResp) {
    return <LoadingWorkspace title="加载任务状态…" />;
  }

  const state = stateResp.values;
  const status = state?.status || "";
  const isResumePending = resumeMutation.isPending;
  const resumeAction = resumeMutation.variables?.action;

  // 1. mutation pending 时显示流式工作区（token 实时渲染 + 节点进度）
  if (isResumePending) {
    if (resumeAction === "select_topic") {
      return (
        <StreamingWorkspace
          title="GLM-5.2 正在撰写草稿…"
          subtitle="根据选题生成小红书正文"
          expectedSeconds="预计 30-60 秒"
          streamingText={resumeMutation.streamingText}
          nodeProgress={resumeMutation.nodeProgress}
        />
      );
    }
    if (resumeAction === "approve") {
      return (
        <StreamingWorkspace
          title="Seedream 正在生成配图…"
          subtitle="根据视觉要点生成 5 张小红书竖图"
          expectedSeconds="预计 60-90 秒"
          streamingText={resumeMutation.streamingText}
          nodeProgress={resumeMutation.nodeProgress}
        />
      );
    }
    if (resumeAction === "reject") {
      return (
        <StreamingWorkspace
          title="GLM-5.2 正在根据修改意见重写…"
          subtitle={`第 ${task.review_count + 2} 版草稿生成中`}
          expectedSeconds="预计 30-60 秒"
          streamingText={resumeMutation.streamingText}
          nodeProgress={resumeMutation.nodeProgress}
        />
      );
    }
  }

  // 2. 根据后端 status 切换工作区
  // 待选题
  if (status === "topics_generated") {
    // 选题来源：优先 interrupt_info.options，fallback 到 values.generated_topics
    const topics =
      stateResp.interrupt_info?.action_required === "select_topic"
        ? stateResp.interrupt_info.options
        : state?.generated_topics || [];

    return (
      <TopicSelector
        task={task}
        topics={topics}
        loading={false}
        error={null}
        onConfirm={(threadId, selected) => {
          resumeMutation.mutate({ action: "select_topic", data: selected });
        }}
      />
    );
  }

  // 待审稿
  if (status === "draft_generated") {
    return (
      <DraftReviewer
        task={task}
        state={state}
        loading={false}
        loadingAction={null}
        error={null}
        onApprove={(threadId) => {
          resumeMutation.mutate({ action: "approve" });
        }}
        onReject={(threadId, feedback) => {
          incrementReview(threadId);
          resumeMutation.mutate({ action: "reject", data: feedback });
        }}
      />
    );
  }

  // 已完成
  if (status === "completed") {
    return <ResultViewer task={task} state={state} />;
  }

  // 未知/中间态：理论上不会从 /state 观察到，兜底显示 loading
  return (
    <LoadingWorkspace
      title="任务进行中…"
      subtitle={`当前状态：${status || "未知"}`}
      expectedSeconds="请稍候"
    />
  );
}
