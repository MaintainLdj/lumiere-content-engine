import { Loader2 } from "lucide-react";

interface LoadingWorkspaceProps {
  title?: string;
  subtitle?: string;
  expectedSeconds?: string;
}

/** 中间态/loading 占位：mutation pending 时显示 */
export function LoadingWorkspace({
  title = "正在处理…",
  subtitle,
  expectedSeconds,
}: LoadingWorkspaceProps) {
  return (
    <div className="flex flex-col items-center justify-center h-full text-center p-8">
      <Loader2 size={32} className="text-brand-primary animate-spin mb-4" />
      <h2 className="text-base font-medium text-brand-text mb-1">{title}</h2>
      {subtitle && <p className="text-sm text-brand-text-muted">{subtitle}</p>}
      {expectedSeconds && (
        <p className="text-xs text-brand-text-muted mt-2">预计需要 {expectedSeconds}</p>
      )}
    </div>
  );
}
