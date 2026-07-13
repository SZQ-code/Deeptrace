import { useCallback, useEffect, useState } from "react";

import { api } from "./api";
import { EmptyState } from "./components/EmptyState";
import { NewResearchDialog } from "./components/NewResearchDialog";
import { ResearchWorkspace } from "./components/ResearchWorkspace";
import { Sidebar } from "./components/Sidebar";
import type { HealthResponse, ResearchRequest, TaskSummary } from "./types";

export function App() {
  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [bootError, setBootError] = useState<string | null>(null);

  const loadTasks = useCallback(async () => {
    const next = await api.tasks();
    setTasks(next);
    setSelectedTaskId((current) => current ?? next[0]?.id ?? null);
  }, []);

  useEffect(() => {
    void Promise.all([api.health().then(setHealth), loadTasks()]).catch((reason) => {
      setBootError(reason instanceof Error ? reason.message : "DeepTrace API 未连接。");
    });
  }, [loadTasks]);

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "n") {
        event.preventDefault();
        setDialogOpen(true);
      }
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, []);

  const createTask = async (request: ResearchRequest) => {
    const task = await api.createTask(request);
    await loadTasks();
    setSelectedTaskId(task.id);
  };

  return (
    <div className="app-shell">
      <Sidebar
        tasks={tasks}
        selectedTaskId={selectedTaskId}
        health={health}
        onSelect={setSelectedTaskId}
        onCreate={() => setDialogOpen(true)}
      />
      {selectedTaskId ? (
        <ResearchWorkspace taskId={selectedTaskId} onTaskChanged={loadTasks} />
      ) : (
        <EmptyState onCreate={() => setDialogOpen(true)} />
      )}
      {bootError && (
        <div className="connection-banner" role="alert">
          <strong>API 未连接</strong>
          <span>{bootError}</span>
          <button type="button" onClick={() => window.location.reload()}>
            重试
          </button>
        </div>
      )}
      <NewResearchDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        onCreate={createTask}
      />
    </div>
  );
}
