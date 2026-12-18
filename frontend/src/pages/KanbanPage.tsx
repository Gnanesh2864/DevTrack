import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { KanbanSquare, Plus } from 'lucide-react';
import { projectsApi, tasksApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import { useToast } from '../context/ToastContext';
import { extractApiError } from '../utils/format';
import { Button, EmptyState, ErrorBanner, Skeleton } from '../components/ui';
import { KanbanBoard } from '../components/kanban/KanbanBoard';
import { CreateTaskModal } from '../components/tasks/CreateTaskModal';
import type { PaginatedResponse, Task, TaskStatus } from '../types';

export function KanbanPage() {
  const { activeWorkspaceId } = useWorkspace();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedProjectId = searchParams.get('project_id') || '';
  const [priorityFilter, setPriorityFilter] = useState('');
  const [createStatus, setCreateStatus] = useState<TaskStatus>('todo');
  const [createOpen, setCreateOpen] = useState(false);

  const queryClient = useQueryClient();
  const toast = useToast();

  const { data: projectsData } = useQuery({
    queryKey: ['projects', activeWorkspaceId],
    queryFn: () => projectsApi.list(activeWorkspaceId!),
    enabled: !!activeWorkspaceId,
  });
  const projects = projectsData ?? [];

  // Clear stale project_id when switching workspaces so we never request a foreign project
  useEffect(() => {
    if (selectedProjectId && projectsData && !projectsData.some((p) => p.id === selectedProjectId)) {
      const next = new URLSearchParams(searchParams);
      next.delete('project_id');
      setSearchParams(next, { replace: true });
    }
  }, [projectsData, selectedProjectId, searchParams, setSearchParams]);

  const queryKey = ['tasks', 'board', activeWorkspaceId, selectedProjectId, priorityFilter];

  const { data, isLoading, error, refetch } = useQuery({
    queryKey,
    queryFn: () =>
      tasksApi.list({
        workspace_id: activeWorkspaceId!,
        project_id: selectedProjectId || undefined,
        priority: priorityFilter || undefined,
        sort_by: 'position',
        sort_dir: 'asc',
        page_size: 200,
      }),
    enabled: !!activeWorkspaceId,
  });

  const moveMutation = useMutation({
    mutationFn: ({ taskId, status, position }: { taskId: string; status: TaskStatus; position: number }) =>
      tasksApi.move(taskId, { status, position }),
    onMutate: async ({ taskId, status, position }) => {
      await queryClient.cancelQueries({ queryKey });
      const previous = queryClient.getQueryData<PaginatedResponse<Task>>(queryKey);
      if (previous) {
        queryClient.setQueryData<PaginatedResponse<Task>>(queryKey, {
          ...previous,
          items: previous.items.map((item) =>
            item.id === taskId ? { ...item, status, position } : item
          ),
        });
      }
      return { previous };
    },
    onError: (err, _vars, ctx) => {
      if (ctx?.previous) {
        queryClient.setQueryData(queryKey, ctx.previous);
      }
      toast.error('Move failed', extractApiError(err));
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      queryClient.invalidateQueries({ queryKey: ['activities'] });
    },
  });

  const handleOpenCreate = (status: TaskStatus) => {
    setCreateStatus(status);
    setCreateOpen(true);
  };

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Kanban Board</h1>
          <p className="text-sm text-slate-500">
            Drag and drop tasks across columns to update workflow status in real time.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedProjectId}
            onChange={(e) => {
              const next = new URLSearchParams(searchParams);
              if (e.target.value) next.set('project_id', e.target.value);
              else next.delete('project_id');
              setSearchParams(next);
            }}
            aria-label="Filter board by project"
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 shadow-xs focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.key} — {p.name}
              </option>
            ))}
          </select>

          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            aria-label="Filter board by priority"
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 shadow-xs focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All priorities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>

          <Button onClick={() => handleOpenCreate('todo')} disabled={projects.length === 0}>
            <Plus className="h-4 w-4" />
            Add Task
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={extractApiError(error)} onRetry={() => refetch()} />}

      {isLoading ? (
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-3 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-[420px]" />)}
        </div>
      ) : projects.length === 0 ? (
        <EmptyState
          icon={<KanbanSquare className="h-5 w-5" />}
          title="Create a project first"
          description="Your Kanban board needs at least one project to organize tasks."
        />
      ) : (
        <KanbanBoard
          tasks={data?.items ?? []}
          onMoveTask={(taskId, status, position) => moveMutation.mutate({ taskId, status, position })}
          onAddClick={handleOpenCreate}
        />
      )}

      <CreateTaskModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        defaultProjectId={selectedProjectId || undefined}
        defaultStatus={createStatus}
      />
    </div>
  );
}
