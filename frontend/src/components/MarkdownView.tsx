import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface MarkdownViewProps {
  content: string;
  className?: string;
}

/** Markdown 渲染组件，统一加 prose-lumiere 样式 */
export function MarkdownView({ content, className = "" }: MarkdownViewProps) {
  if (!content) {
    return <div className="text-brand-text-muted text-sm">（空内容）</div>;
  }
  return (
    <div className={`prose-lumiere ${className}`}>
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
    </div>
  );
}
