import { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Header } from "./components/Header";
import { Sidebar } from "./components/Sidebar";
import { NewTaskModal } from "./components/NewTaskModal";
import { MainWorkspace } from "./components/workspaces/MainWorkspace";
import { TaskContext } from "./store/TaskContext";
import type { TaskContextValue } from "./store/TaskContext";
import { useTaskList } from "./store/useTaskList";
import { useStartWorkflow } from "./hooks/useWorkflowMutation";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

/**
 * 外层：建 Context Provider。
 * 这里只负责把 useTaskList 的数据塞进 Provider，不调用任何依赖 Context 的 hook。
 */
function AppInner() {
  const taskList = useTaskList();

  const contextValue: TaskContextValue = {
    tasks: taskList.tasks,
    currentTaskId: taskList.currentTaskId,
    selectTask: taskList.selectTask,
    addTask: taskList.addTask,
    updateTask: taskList.updateTask,
    removeTask: taskList.removeTask,
    setTasks: taskList.setTasks,
  };

  return (
    <TaskContext.Provider value={contextValue}>
      <AppContent
        hydrated={taskList.hydrated}
        tasks={taskList.tasks}
        currentTaskId={taskList.currentTaskId}
        invalidTaskIds={new Set<string>()}
        onSelect={taskList.selectTask}
      />
    </TaskContext.Provider>
  );
}

/**
 * 内层：在 Provider 内部，可以安全调用 useStartWorkflow 等依赖 Context 的 hook。
 * modal 状态放这里，因为 NewTaskModal 的 onSubmit 要用 startMutation。
 */
interface AppContentProps {
  hydrated: boolean;
  tasks: ReturnType<typeof useTaskList>["tasks"];
  currentTaskId: string | null;
  invalidTaskIds: Set<string>;
  onSelect: (id: string) => void;
}

function AppContent({
  hydrated,
  tasks,
  currentTaskId,
  invalidTaskIds,
  onSelect,
}: AppContentProps) {
  const [modalOpen, setModalOpen] = useState(false);
  const startMutation = useStartWorkflow();

  const handleStart = (topic_direction: string, target_audience: string) => {
    startMutation.mutate(
      { topic_direction, target_audience },
      {
        onSuccess: () => setModalOpen(false),
      }
    );
  };

  return (
    <>
      <div className="flex flex-col h-screen overflow-hidden">
        <Header onNewTask={() => setModalOpen(true)} />
        <div className="flex flex-1 overflow-hidden">
          <Sidebar
            tasks={tasks}
            currentTaskId={currentTaskId}
            invalidTaskIds={invalidTaskIds}
            onSelect={onSelect}
          />
          <main className="flex-1 overflow-hidden bg-brand-bg">
            {hydrated ? (
              <MainWorkspace />
            ) : (
              <div className="flex items-center justify-center h-full text-brand-text-muted text-sm">
                正在恢复任务列表…
              </div>
            )}
          </main>
        </div>
      </div>

      <NewTaskModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSubmit={handleStart}
        loading={startMutation.isPending}
        error={startMutation.error?.message || null}
      />
    </>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppInner />
    </QueryClientProvider>
  );
}
