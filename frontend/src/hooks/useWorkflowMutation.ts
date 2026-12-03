import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { workflowApi } from "../api/client";
import { useTaskContext } from "../store/TaskContext";
import type { NodeProgress, ResumeAction } from "../types/workflow";

/** token 批量 flush 间隔（ms）：token 事件很频繁，逐个 setState 会卡渲染 */
const FLUSH_INTERVAL_MS = 100;

/**
 * token 缓冲 + 定时批量 flush 的工具集（两个流式 hook 共用的内部逻辑）。
 * 返回 state 与操作函数，组件卸载时自动清理定时器。
 */
function useTokenBuffer() {
  const bufRef = useRef("");
  const timerRef = useRef<number | null>(null);
  const errorRef = useRef<string | null>(null);
  const [streamingText, setStreamingText] = useState("");
  const [nodeProgress, setNodeProgress] = useState<NodeProgress[]>([]);

  const flushBuffer = () => {
    if (bufRef.current) {
      setStreamingText((prev) => prev + bufRef.current);
      bufRef.current = "";
    }
  };

  const stopFlushTimer = () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    flushBuffer();
  };

  // 卸载时清理定时器，防止内存泄漏
  useEffect(() => () => stopFlushTimer(), []);

  /** 每次流开始前重置状态并启动 flush 定时器 */
  const beginStream = () => {
    bufRef.current = "";
    errorRef.current = null;
    setStreamingText("");
    setNodeProgress([]);
    timerRef.current = window.setInterval(flushBuffer, FLUSH_INTERVAL_MS);
  };

  /** 流结束后停定时器并冲刷剩余 buffer */
  const endStream = () => {
    stopFlushTimer();
  };

  return {
    streamingText,
    nodeProgress,
    setNodeProgress,
    errorRef,
    beginStream,
    endStream,
    /** 追加一段 token 到缓冲区，等下一次 flush 统一渲染 */
    appendToken: (content: string) => {
      bufRef.current += content;
    },
  };
}

/**
 * 流式发起新任务。
 * init 事件到达时立即建卡片并选中（侧边栏秒出新任务，不用等流结束），
 * done 后 invalidate /state 查询让工作区马上切到选题界面。
 */
export function useStartWorkflow() {
  const { addTask, selectTask, updateTask } = useTaskContext();
  const queryClient = useQueryClient();
  const stream = useTokenBuffer();
  const threadIdRef = useRef<string | null>(null);

  const mutation = useMutation({
    mutationFn: async ({
      topic_direction,
      target_audience,
    }: {
      topic_direction: string;
      target_audience?: string;
    }) => {
      threadIdRef.current = null;
      stream.beginStream();

      await workflowApi.streamStart(
        topic_direction,
        target_audience ?? "skincare",
        (event) => {
          switch (event.type) {
            case "init":
              // 流一打开就建卡片并选中
              threadIdRef.current = event.data.thread_id;
              addTask({
                thread_id: event.data.thread_id,
                topic_direction,
                status: "started",
                created_at: Date.now(),
                review_count: 0,
              });
              selectTask(event.data.thread_id);
              break;
            case "token":
              // start 阶段只有 plan_topics（输出 JSON），不渲染正文
              break;
            case "node_update":
              stream.setNodeProgress((prev) => [
                ...prev,
                { node: event.data.node, status: event.data.status },
              ]);
              break;
            case "done":
              updateTask(event.data.thread_id, { status: event.data.status });
              break;
            case "error":
              stream.errorRef.current = event.data.message;
              break;
          }
        },
      );
      stream.endStream();
      // 流内 error 事件转成 mutation error，复用现有错误展示链路
      if (stream.errorRef.current) {
        throw new Error(stream.errorRef.current);
      }
      return threadIdRef.current;
    },

    onSuccess: (threadId) => {
      // 立即刷新任务 state，工作区马上切到 TopicSelector（不等 10s 轮询）
      if (threadId) {
        queryClient.invalidateQueries({ queryKey: ["task-state", threadId] });
      }
    },
  });

  return {
    streamingText: stream.streamingText,
    nodeProgress: stream.nodeProgress,
    ...mutation,
  };
}

/**
 * 流式恢复工作流（选题/审核后继续）。
 * write_draft 的 LLM token 实时累积到 streamingText，
 * 节点进度累积到 nodeProgress，供 StreamingWorkspace 渲染。
 */
export function useResumeWorkflow(threadId: string | null) {
  const { updateTask } = useTaskContext();
  const queryClient = useQueryClient();
  const stream = useTokenBuffer();

  const mutation = useMutation({
    mutationFn: async ({
      action,
      data,
    }: {
      action: ResumeAction;
      data?: string;
    }) => {
      if (!threadId) throw new Error("未选中任务");
      stream.beginStream();

      await workflowApi.streamResume(threadId, { action, data }, (event) => {
        switch (event.type) {
          case "token":
            // 只缓冲文章正文 token；视觉要点是 JSON，不渲染
            if (event.data.node === "write_draft") {
              stream.appendToken(event.data.content);
            }
            break;
          case "node_update":
            stream.setNodeProgress((prev) => [
              ...prev,
              { node: event.data.node, status: event.data.status },
            ]);
            break;
          case "done":
            updateTask(threadId, { status: event.data.status });
            break;
          case "error":
            stream.errorRef.current = event.data.message;
            break;
        }
      });
      stream.endStream();
      if (stream.errorRef.current) {
        throw new Error(stream.errorRef.current);
      }
      return true;
    },

    onSuccess: () => {
      // 立即刷新任务 state，让审稿/结果界面马上出现
      if (threadId) {
        queryClient.invalidateQueries({ queryKey: ["task-state", threadId] });
      }
    },
  });

  return {
    streamingText: stream.streamingText,
    nodeProgress: stream.nodeProgress,
    ...mutation,
  };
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
