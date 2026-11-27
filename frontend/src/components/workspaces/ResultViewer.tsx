import { useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import { MarkdownView } from "../MarkdownView";
import { ImageGallery } from "../ImageGallery";
import type { AgentState } from "../../types/workflow";
import { copyToClipboard } from "../../utils/time";

interface ResultViewerProps {
  task: { thread_id: string; topic_direction: string };
  state: AgentState;
}

/** 成品展示：左侧图片网格，右侧 markdown 文章，顶部有复制/下载按钮 */
export function ResultViewer({ task, state }: ResultViewerProps) {
  const [copied, setCopied] = useState(false);

  const article = state.article_content || "";
  const images = state.image_urls || [];
  const visualPoints = state.visual_points || [];

  const handleCopy = async () => {
    const ok = await copyToClipboard(article);
    if (ok) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleDownloadImages = async () => {
    // 简单实现：逐个在新标签打开
    for (const url of images) {
      window.open(url, "_blank");
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* 顶部工具栏 */}
      <div className="flex items-center justify-between px-6 py-3 border-b border-brand-border bg-white">
        <div>
          <h2 className="text-base font-semibold text-brand-text">{state.selected_topic}</h2>
          <p className="text-xs text-brand-text-muted mt-0.5">
            {task.topic_direction} · 共 {images.length} 张配图
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={handleCopy} className="btn-ghost flex items-center gap-1">
            {copied ? <Check size={14} /> : <Copy size={14} />}
            {copied ? "已复制" : "复制文案"}
          </button>
          <button onClick={handleDownloadImages} className="btn-ghost flex items-center gap-1">
            <Download size={14} />
            打开图片
          </button>
        </div>
      </div>

      <div className="flex flex-1 overflow-hidden">
        {/* 左侧：图片 */}
        <div className="w-2/5 overflow-y-auto p-6 bg-brand-bg">
          <h3 className="text-sm font-medium text-brand-text mb-3">配图（{images.length}）</h3>
          <ImageGallery urls={images} columns={2} />

          {visualPoints.length > 0 && (
            <div className="mt-6">
              <h3 className="text-sm font-medium text-brand-text mb-2">视觉要点</h3>
              <ul className="space-y-1">
                {visualPoints.map((p, i) => (
                  <li key={i} className="text-xs text-brand-text-muted flex gap-2">
                    <span className="text-brand-primary">{i + 1}.</span>
                    <span>{p}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* 右侧：文章 */}
        <div className="flex-1 overflow-y-auto p-6">
          <div className="card p-6 max-w-3xl mx-auto">
            <MarkdownView content={article} />
          </div>
        </div>
      </div>
    </div>
  );
}
