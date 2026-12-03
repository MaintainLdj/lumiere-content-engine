import { useEffect, useRef } from "react";
import { Loader2 } from "lucide-react";
import { MarkdownView } from "../MarkdownView";
import { NODE_LABELS } from "../../types/workflow";
import type { NodeProgress } from "../../types/workflow";

interface StreamingWorkspaceProps {
    title: string;
    subtitle?: string;
    expectedSeconds?: string;
    /** 实时渲染的文章正文（无 token 的阶段为空串） */
    streamingText?: string;
    /** 节点进度列表（node_update 事件累积） */
    nodeProgress: NodeProgress[];
}

/**
 * 流式工作区：LLM token 实时渲染 + 节点进度条，替代纯转圈 Loading。
 * - write_draft 阶段：文章逐字出现，自动滚动跟随打字进度
 * - generate_images 等无 token 阶段：显示当前节点进度文案
 */
export function StreamingWorkspace({
    title,
    subtitle,
    expectedSeconds,
    streamingText = "",
    nodeProgress,
}: StreamingWorkspaceProps) {
    const scrollRef = useRef<HTMLDivElement>(null);

    // 内容变化时自动滚到底部
    useEffect(() => {
        const el = scrollRef.current;
        if (el) el.scrollTop = el.scrollHeight;
    }, [streamingText]);

    const latestNode = nodeProgress[nodeProgress.length - 1];

    return (
        <div className="flex flex-col h-full p-8">
            <div className="flex items-center gap-3 mb-1">
                <Loader2 size={20} className="text-brand-primary animate-spin" />
                <h2 className="text-base font-medium text-brand-text">{title}</h2>
                {expectedSeconds && (
                    <span className="text-xs text-brand-text-muted">{expectedSeconds}</span>
                )}
            </div>
            {subtitle && (
                <p className="text-sm text-brand-text-muted mb-3">{subtitle}</p>
            )}

            {/* 节点进度链 */}
            {nodeProgress.length > 0 && (
                <div className="flex flex-wrap gap-2 mb-4">
                    {nodeProgress.map((p, i) => {
                        const isLatest = i === nodeProgress.length - 1;
                        return (
                            <span
                                key={`${p.node}-${i}`}
                                className={
                                    isLatest
                                        ? "px-2 py-0.5 rounded-full text-xs bg-brand-primary/10 text-brand-primary"
                                        : "px-2 py-0.5 rounded-full text-xs bg-gray-100 text-brand-text-muted"
                                }
                            >
                                {NODE_LABELS[p.node] || p.node}
                                {isLatest && "…"}
                            </span>
                        );
                    })}
                </div>
            )}

            {/* 实时正文（有 token 才渲染） */}
            {streamingText ? (
                <div
                    ref={scrollRef}
                    className="flex-1 overflow-y-auto rounded-card bg-white shadow-card p-5"
                >
                    <MarkdownView content={streamingText} />
                    {/* 打字机光标 */}
                    <span className="inline-block w-2 h-4 align-text-bottom bg-brand-primary animate-pulse" />
                </div>
            ) : (
                <div className="flex-1 flex items-center justify-center">
                    <p className="text-sm text-brand-text-muted">
                        {latestNode
                            ? `${NODE_LABELS[latestNode.node] || latestNode.node}…`
                            : "正在处理…"}
                    </p>
                </div>
            )}
        </div>
    );
}
