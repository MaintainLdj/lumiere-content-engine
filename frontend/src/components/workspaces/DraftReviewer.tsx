import { useState } from "react";
import { Check, Loader2, RotateCcw } from "lucide-react";
import { MarkdownView } from "../MarkdownView";
import type { AgentState } from "../../types/workflow";

interface DraftReviewerProps {
  task: {
    thread_id: string;
    topic_direction: string;
    review_count: number;
  };
  state: AgentState;
  loading: boolean;
  loadingAction: "approve" | "reject" | null;
  error: string | null;
  onApprove: (threadId: string) => void;
  onReject: (threadId: string, feedback: string) => void;
}

/** 审稿界面：左侧 markdown 草稿，右侧修改意见 + 通过/驳回按钮 */
export function DraftReviewer({
  task,
  state,
  loading,
  loadingAction,
  error,
  onApprove,
  onReject,
}: DraftReviewerProps) {
  const [feedback, setFeedback] = useState("");
  const draft = state.article_content || "";
  const version = task.review_count + 1;

  const handleApprove = () => onApprove(task.thread_id);
  const handleReject = () => {
    if (!feedback.trim()) return;
    onReject(task.thread_id, feedback.trim());
  };

  return (
    <div className="flex h-full">
      {/* 左侧：草稿 */}
      <div className="flex-1 overflow-y-auto p-6">
        <div className="max-w-3xl mx-auto">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-lg font-semibold text-brand-text">{state.selected_topic}</h2>
              <p className="text-xs text-brand-text-muted mt-0.5">
                {task.topic_direction} · 草稿第 {version} 版
              </p>
            </div>
          </div>
          <div className="card p-6">
            <MarkdownView content={draft} />
          </div>
        </div>
      </div>

      {/* 右侧：审稿操作区 */}
      <div className="w-80 flex-shrink-0 bg-white border-l border-brand-border p-6 flex flex-col">
        <h3 className="text-sm font-semibold text-brand-text mb-3">审稿</h3>

        <div className="mb-4">
          <label className="block text-xs font-medium text-brand-text-muted mb-1.5">
            修改意见（驳回时填写）
          </label>
          <textarea
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            placeholder="如：第三段太干，补充敏感肌适用性；结尾加一句购买建议"
            rows={6}
            className="w-full px-3 py-2 rounded-btn border border-brand-border focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary text-sm resize-none"
            disabled={loading}
          />
        </div>

        {error && (
          <div className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-btn mb-3">{error}</div>
        )}

        <div className="space-y-2 mt-auto">
          <button
            onClick={handleApprove}
            disabled={loading}
            className="btn-primary w-full flex items-center justify-center gap-2"
          >
            {loadingAction === "approve" ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                生成图片中…
              </>
            ) : (
              <>
                <Check size={16} />
                通过，生成图片
              </>
            )}
          </button>

          <button
            onClick={handleReject}
            disabled={loading || !feedback.trim()}
            className="btn-secondary w-full flex items-center justify-center gap-2"
          >
            {loadingAction === "reject" ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                重新生成中…
              </>
            ) : (
              <>
                <RotateCcw size={16} />
                驳回重写
              </>
            )}
          </button>
        </div>

        {loading && (
          <div className="mt-4 p-3 bg-brand-bg rounded-btn text-xs text-brand-text-muted">
            <div className="flex items-center gap-2 mb-1">
              <Loader2 size={12} className="animate-spin" />
              <span>
                {loadingAction === "approve"
                  ? "Seedream 正在生成 5 张配图…"
                  : "GLM-5.2 正在根据修改意见重写…"}
              </span>
            </div>
            <p>这一步通常需要 {loadingAction === "approve" ? "60-90" : "30-60"} 秒</p>
          </div>
        )}
      </div>
    </div>
  );
}
