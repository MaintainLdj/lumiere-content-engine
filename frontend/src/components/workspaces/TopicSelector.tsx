import { useState } from "react";
import { Loader2 } from "lucide-react";

interface TopicSelectorProps {
  task: { thread_id: string; topic_direction: string };
  topics: string[];
  loading: boolean;
  error: string | null;
  onConfirm: (threadId: string, selectedTopic: string) => void;
}

/** 选题界面：展示 LLM 生成的选题，用户选一个确认 */
export function TopicSelector({ task, topics, loading, error, onConfirm }: TopicSelectorProps) {
  const [selected, setSelected] = useState<string | null>(null);

  const handleConfirm = () => {
    if (selected) onConfirm(task.thread_id, selected);
  };

  return (
    <div className="max-w-3xl mx-auto p-8">
      <div className="mb-6">
        <h2 className="text-xl font-semibold text-brand-text mb-1">{task.topic_direction}</h2>
        <p className="text-sm text-brand-text-muted">
          LLM 已生成 {topics.length} 个选题，选择一个继续写作
        </p>
      </div>

      <div className="space-y-2 mb-6">
        {topics.map((topic, i) => (
          <label
            key={i}
            className={`flex items-start gap-3 p-4 rounded-card border cursor-pointer transition-all
              ${
                selected === topic
                  ? "border-brand-primary bg-brand-primary-light"
                  : "border-brand-border bg-white hover:border-brand-primary/40"
              }`}
          >
            <input
              type="radio"
              name="topic"
              value={topic}
              checked={selected === topic}
              onChange={() => setSelected(topic)}
              className="mt-0.5 accent-brand-primary"
            />
            <span className="text-sm text-brand-text flex-1">{topic}</span>
          </label>
        ))}

        {topics.length === 0 && (
          <div className="text-center py-8 text-brand-text-muted text-sm">
            暂无选题数据
          </div>
        )}
      </div>

      {error && (
        <div className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-btn mb-4">{error}</div>
      )}

      <div className="flex justify-end">
        <button
          onClick={handleConfirm}
          disabled={!selected || loading}
          className="btn-primary flex items-center gap-2"
        >
          {loading ? (
            <>
              <Loader2 size={16} className="animate-spin" />
              正在生成草稿…
            </>
          ) : (
            "确认选题 →"
          )}
        </button>
      </div>

      {loading && (
        <div className="mt-6 p-4 bg-brand-bg rounded-card text-sm text-brand-text-muted">
          <div className="flex items-center gap-2 mb-2">
            <Loader2 size={14} className="animate-spin" />
            <span>GLM-5.2 正在撰写小红书正文…</span>
          </div>
          <p className="text-xs">这一步通常需要 30-60 秒，请耐心等待</p>
        </div>
      )}
    </div>
  );
}
