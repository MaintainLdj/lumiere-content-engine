import { useState } from "react";
import { AUDIENCE_OPTIONS } from "../types/workflow";

interface NewTaskModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (topic_direction: string, target_audience: string) => void;
  loading?: boolean;
  error?: string | null;
}

export function NewTaskModal({ open, onClose, onSubmit, loading, error }: NewTaskModalProps) {
  const [topic, setTopic] = useState("");
  const [audience, setAudience] = useState("skincare");

  if (!open) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) return;
    onSubmit(topic.trim(), audience);
  };

  const handleClose = () => {
    setTopic("");
    setAudience("skincare");
    onClose();
  };

  return (
    <div
      className="fixed inset-0 bg-black/30 backdrop-blur-sm flex items-center justify-center z-50"
      onClick={handleClose}
    >
      <div
        className="bg-white rounded-card shadow-card p-6 w-[480px] max-w-[90vw]"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 className="text-lg font-semibold text-brand-text mb-4">新建内容任务</h2>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-brand-text mb-1.5">
              选题方向 <span className="text-brand-primary">*</span>
            </label>
            <input
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="如：秋冬敏感肌保湿精华"
              className="w-full px-3 py-2 rounded-btn border border-brand-border focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary text-sm"
              autoFocus
              disabled={loading}
            />
            <p className="text-xs text-brand-text-muted mt-1">
              建议具体到品类 + 肤质 + 季节，生成效果更好
            </p>
          </div>

          <div>
            <label className="block text-sm font-medium text-brand-text mb-1.5">目标受众</label>
            <select
              value={audience}
              onChange={(e) => setAudience(e.target.value)}
              className="w-full px-3 py-2 rounded-btn border border-brand-border focus:border-brand-primary focus:outline-none text-sm bg-white"
              disabled={loading}
            >
              {AUDIENCE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          {error && (
            <div className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-btn">{error}</div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={handleClose} className="btn-secondary" disabled={loading}>
              取消
            </button>
            <button type="submit" className="btn-primary" disabled={loading || !topic.trim()}>
              {loading ? "生成选题中…" : "开始生成"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
