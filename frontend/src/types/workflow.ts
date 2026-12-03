/**
 * 后端接口契约的类型定义。
 * 对照 backend/app/api/v1/workflow.py 和 backend/app/graph/state.py。
 */

/** 后端 AgentState 的关键字段（前端用到的部分） */
export interface AgentState {
  topic_direction: string;
  target_audience: string;
  generated_topics: string[];
  selected_topic: string;
  article_content: string;
  review_feedback: string;
  visual_points: string[];
  image_urls: string[];
  status: string;
  // state 里也有 interrupt_info 字段，但那是节点 return 的空对象，
  // 真正的中断信息在顶层 interrupt_info，前端忽略 values.interrupt_info
}

/** 中断信息（discriminated union，对应 human.py 两种 interrupt payload） */
export type InterruptInfo =
  | {
    action_required: "select_topic";
    message: string;
    options: string[];
  }
  | {
    action_required: "review";
    message: string;
    draft: string;
    options: ["approve", "reject"];
  }
  | null;

/** done 事件携带的收尾数据（对齐后端 _stream_graph_events 的 done payload） */
export interface StreamDoneData {
  thread_id: string;
  status: string;
  message: string;
  is_completed: boolean;
  next_nodes: string[];
  result: WorkflowResult | null;
  interrupt_info: InterruptInfo;
  values: Partial<AgentState>;
}

/** SSE 流式事件（POST /workflow/stream/*），格式: {"type": "...", "data": {...}} */
export type StreamEvent =
  | { type: "init"; data: { thread_id: string } }
  | { type: "token"; data: { node: string; content: string } }
  | { type: "node_update"; data: { node: string; status: string } }
  | { type: "interrupt"; data: { interrupt_info: InterruptInfo } }
  | { type: "done"; data: StreamDoneData }
  | { type: "error"; data: { message: string } };

/** 节点进度条目（node_update 事件累积） */
export interface NodeProgress {
  node: string;
  status: string;
}

/** graph 节点名 → 中文进度文案 */
export const NODE_LABELS: Record<string, string> = {
  plan_topics: "生成选题",
  human_selection: "等待选择选题",
  write_draft: "撰写文章",
  human_review: "等待审核",
  extract_visuals: "提炼视觉要点",
  generate_images: "生成配图",
};

/** GET /workflow/state/{thread_id} 响应 */
export interface StateResponse {
  values: AgentState;
  next: string[];
  interrupt_info: InterruptInfo;
}

/** POST /workflow/resume 请求的 action 类型 */
export type ResumeAction = "select_topic" | "approve" | "reject";

/** POST /workflow/resume 请求 */
export interface ResumeRequest {
  action: ResumeAction;
  data?: string;
}

/** 完成时的结果对象 */
export interface WorkflowResult {
  article_content: string;
  visual_points: string[];
  image_urls: string[];
}

/** localStorage 持久化的任务摘要（现仅存当前选中 thread_id） */
export interface StoredTask {
  thread_id: string;
  topic_direction: string;
  status: string;
  created_at: number;
  review_count: number;
}

/** GET /workflow/list 响应中的任务摘要（后端数据库返回） */
export interface TaskSummary {
  thread_id: string;
  topic_direction: string;
  status: string;
  is_completed: boolean;
  updated_at: string;
}

/** GET /workflow/list 响应 */
export interface TaskListResponse {
  tasks: TaskSummary[];
}

/** DELETE /workflow/{thread_id} 响应 */
export interface DeleteTaskResponse {
  thread_id: string;
  deleted: boolean;
}

/** 前端任务分组 */
export type TaskGroupKey =
  | "pending_topic" // 待选题
  | "pending_review" // 待审稿
  | "in_progress" // 进行中
  | "completed" // 已完成
  | "invalid"; // 失效

/** 状态 → 前端分组映射 */
export const STATUS_TO_GROUP: Record<string, TaskGroupKey> = {
  topics_generated: "pending_topic",
  topic_selected: "in_progress",
  draft_generated: "pending_review",
  review_approved: "in_progress",
  review_rejected: "in_progress",
  visuals_extracted: "in_progress",
  completed: "completed",
};

/** 分组显示配置 */
export const GROUP_LABELS: Record<
  TaskGroupKey,
  { label: string; color: string; dot: string }
> = {
  pending_topic: {
    label: "待选题",
    color: "text-brand-pending",
    dot: "bg-brand-pending",
  },
  pending_review: {
    label: "待审稿",
    color: "text-brand-warning",
    dot: "bg-brand-warning",
  },
  in_progress: {
    label: "进行中",
    color: "text-brand-text-muted",
    dot: "bg-brand-text-muted",
  },
  completed: {
    label: "已完成",
    color: "text-brand-success",
    dot: "bg-brand-success",
  },
  invalid: {
    label: "已失效",
    color: "text-brand-text-muted",
    dot: "bg-gray-300",
  },
};

/** 状态 → 中文提示 */
export const STATUS_LABELS: Record<string, string> = {
  topics_generated: "待选题",
  topic_selected: "写作中",
  draft_generated: "待审稿",
  review_approved: "生成图片中",
  review_rejected: "重新写作中",
  visuals_extracted: "提炼视觉要点中",
  completed: "已完成",
};

/** target_audience 选项 */
export const AUDIENCE_OPTIONS = [
  { value: "skincare", label: "护肤" },
  { value: "makeup", label: "彩妆" },
  { value: "haircare", label: "护发" },
  { value: "bodycare", label: "身体护理" },
];
