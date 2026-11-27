import { Plus } from "lucide-react";

interface HeaderProps {
  onNewTask: () => void;
}

export function Header({ onNewTask }: HeaderProps) {
  return (
    <header className="h-14 flex-shrink-0 bg-white border-b border-brand-border flex items-center justify-between px-6">
      <div className="flex items-center gap-2">
        <div className="w-7 h-7 rounded-lg bg-brand-primary flex items-center justify-center text-white text-sm font-bold">
          L
        </div>
        <h1 className="text-base font-semibold text-brand-text">Lumiere 内容引擎</h1>
        <span className="text-xs text-brand-text-muted ml-1">小红书内容流水线</span>
      </div>

      <button onClick={onNewTask} className="btn-primary flex items-center gap-1.5">
        <Plus size={16} />
        新建任务
      </button>
    </header>
  );
}
