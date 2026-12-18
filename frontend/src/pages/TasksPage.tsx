import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Plus,
  Search,
} from 'lucide-react';
import { projectsApi, tasksApi, workspacesApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import {
  TASK_PRIORITY_META,
  cn,
  extractApiError,
  formatShortDate,
  getStatusMeta,
} from '../utils/format';
import { Avatar, Badge, Button, Card, ErrorBanner, Skeleton } from '../components/ui';
import { CreateTaskModal } from '../components/tasks/CreateTaskModal';

export function TasksPage() {
  const { activeWorkspaceId } = useWorkspace();
  const [searchParams, setSearchParams] = useSearchParams();
  const [createOpen, setCreateOpen] = useState(false);

  const [searchInput, setSearchInput] = useState(searchParams.get('search') || '');
  const status = searchParams.get('status') || '';
  const priority = searchParams.get('priority') || '';
  const projectId = searchParams.get('project_id') || '';
  const assigneeId = searchParams.get('assignee_id') || '';
  const overdue = searchParams.get('overdue') === 'true';
  const sortBy = (searchParams.get('sort_by') || 'created_at') as
    | 'created_at'
    | 'updated_at'
    | 'due_date'
    | 'priority';
  const sortDir = (searchParams.get('sort_dir') || 'desc') as 'asc' | 'desc';
  const page = Number(searchParams.get('page') || 1);

  useEffect(() => {
    setSearchInput(searchParams.get('search') || '');
  }, [searchParams]);

  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== 'page') next.set('page', '1');
    setSearchParams(next);
  };

  const { data: projectsData } = useQuery({
    queryKey: ['projects', activeWorkspaceId],
    queryFn: () => projectsApi.list(activeWorkspaceId!),
    enabled: !!activeWorkspaceId,
  });
  const projects = projectsData ?? [];

  // Clear stale project_id when switching workspaces
  useEffect(() => {
    if (projectId && projectsData && !projectsData.some((p) => p.id === projectId)) {
      const next = new URLSearchParams(searchParams);
      next.delete('project_id');
      next.delete('assignee_id');
      next.set('page', '1');
      setSearchParams(next, { replace: true });
    }
  }, [projectsData, projectId, searchParams, setSearchParams]);

  const { data: members = [] } = useQuery({
    queryKey: ['workspace-members', activeWorkspaceId],
    queryFn: () => workspacesApi.listMembers(activeWorkspaceId!),
    enabled: !!activeWorkspaceId,
  });

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: [
      'tasks',
      'list',
      activeWorkspaceId,
      searchParams.get('search'),
      status,
      priority,
      projectId,
      assigneeId,
      overdue,
      sortBy,
      sortDir,
      page,
    ],
    queryFn: () =>
      tasksApi.list({
        workspace_id: activeWorkspaceId!,
        search: searchParams.get('search') || undefined,
        status: status || undefined,
        priority: priority || undefined,
        project_id: projectId || undefined,
        assignee_id: assigneeId || undefined,
        overdue: overdue || undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: 12,
      }),
    enabled: !!activeWorkspaceId,
  });

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Tasks</h1>
          <p className="text-sm text-slate-500">
            Server-side search, multi-facet filtering, sorting, and pagination.
          </p>
        </div>
        <Button onClick={() => setCreateOpen(true)} disabled={!activeWorkspaceId}>
          <Plus className="h-4 w-4" />
          New Task
        </Button>
      </div>

      {/* Filters Toolbar */}
      <Card className="p-3.5">
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setParam('search', searchInput.trim());
            }}
            className="relative lg:col-span-2"
          >
            <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search title, description, or key..."
              className="h-9 w-full rounded-lg border border-slate-200 bg-white pr-3 pl-8 text-xs focus:border-indigo-500 focus:outline-none"
            />
          </form>

          <select
            value={projectId}
            onChange={(e) => setParam('project_id', e.target.value)}
            aria-label="Filter by project"
            className="h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-xs text-slate-700"
          >
            <option value="">All projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.key} — {p.name}
              </option>
            ))}
          </select>

          <select
            value={status}
            onChange={(e) => setParam('status', e.target.value)}
            aria-label="Filter by status"
            className="h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-xs text-slate-700"
          >
            <option value="">All statuses</option>
            <option value="backlog">Backlog</option>
            <option value="todo">Todo</option>
            <option value="in_progress">In Progress</option>
            <option value="in_review">In Review</option>
            <option value="done">Done</option>
          </select>

          <select
            value={priority}
            onChange={(e) => setParam('priority', e.target.value)}
            aria-label="Filter by priority"
            className="h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-xs text-slate-700"
          >
            <option value="">All priorities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>

          <select
            value={assigneeId}
            onChange={(e) => setParam('assignee_id', e.target.value)}
            aria-label="Filter by assignee"
            className="h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-xs text-slate-700"
          >
            <option value="">All assignees</option>
            <option value="me">Assigned to me</option>
            <option value="unassigned">Unassigned</option>
            {members.map((m) => (
              <option key={m.user.id} value={m.user.id}>
                {m.user.full_name}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-xs">
          <div className="flex items-center gap-3">
            <label className="flex cursor-pointer items-center gap-1.5 text-slate-600">
              <input
                type="checkbox"
                checked={overdue}
                onChange={(e) => setParam('overdue', e.target.checked ? 'true' : '')}
                className="rounded border-slate-300 text-indigo-600"
              />
              Overdue only
            </label>
            {(status || priority || projectId || assigneeId || overdue || searchParams.get('search')) && (
              <button
                type="button"
                onClick={() => setSearchParams({})}
                className="font-medium text-indigo-600 hover:text-indigo-700"
              >
                Clear filters
              </button>
            )}
          </div>

          <div className="flex items-center gap-2">
            <span className="text-slate-400">Sort:</span>
            <select
              value={sortBy}
              onChange={(e) => setParam('sort_by', e.target.value)}
              className="h-7 rounded border border-slate-200 bg-white px-2 text-xs text-slate-700"
            >
              <option value="created_at">Created date</option>
              <option value="priority">Priority</option>
              <option value="due_date">Due date</option>
              <option value="updated_at">Last updated</option>
            </select>
            <button
              type="button"
              onClick={() => setParam('sort_dir', sortDir === 'desc' ? 'asc' : 'desc')}
              className="h-7 rounded border border-slate-200 bg-white px-2 font-medium text-slate-600 hover:bg-slate-50"
            >
              {sortDir === 'desc' ? 'Desc' : 'Asc'}
            </button>
          </div>
        </div>
      </Card>

      {error && <ErrorBanner message={extractApiError(error)} onRetry={() => refetch()} />}

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50/80 text-xs text-slate-500">
              <tr>
                <th className="px-4 py-3 font-medium">Key</th>
                <th className="px-4 py-3 font-medium">Task</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Priority</th>
                <th className="px-4 py-3 font-medium">Assignee</th>
                <th className="px-4 py-3 font-medium">Due Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {isLoading ? (
                Array.from({ length: 5 }).map((_, i) => (
                  <tr key={i}>
                    <td colSpan={6} className="px-4 py-3">
                      <Skeleton className="h-6 w-full" />
                    </td>
                  </tr>
                ))
              ) : (data?.items ?? []).length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-xs text-slate-400">
                    No tasks match your current filters.
                  </td>
                </tr>
              ) : (
                data!.items.map((t) => {
                  const sm = getStatusMeta(t.status);
                  const pm = TASK_PRIORITY_META[t.priority];
                  return (
                    <tr key={t.id} className="transition hover:bg-slate-50/70">
                      <td className="px-4 py-3 font-mono text-xs text-slate-500">{t.identifier}</td>
                      <td className="px-4 py-3">
                        <Link
                          to={`/tasks/${t.id}`}
                          className="font-medium text-slate-900 hover:text-indigo-600"
                        >
                          {t.title}
                        </Link>
                        {t.labels.length > 0 && (
                          <div className="mt-1 flex flex-wrap gap-1">
                            {t.labels.slice(0, 3).map((l) => (
                              <span
                                key={l}
                                className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600"
                              >
                                {l}
                              </span>
                            ))}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <Badge className={`${sm.badgeBg} ${sm.badgeText} ring-transparent`}>
                          {sm.label}
                        </Badge>
                      </td>
                      <td className="px-4 py-3">
                        <Badge className={pm.badgeClass}>{pm.label}</Badge>
                      </td>
                      <td className="px-4 py-3">
                        {t.assignee ? (
                          <div className="flex items-center gap-2 text-xs text-slate-700">
                            <Avatar name={t.assignee.full_name} color={t.assignee.avatar_color} size="xs" />
                            <span>{t.assignee.full_name}</span>
                          </div>
                        ) : (
                          <span className="text-xs text-slate-400">Unassigned</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <span
                          className={cn(
                            'inline-flex items-center gap-1',
                            t.is_overdue ? 'font-semibold text-rose-600' : 'text-slate-500'
                          )}
                        >
                          {t.is_overdue && <AlertTriangle className="h-3 w-3" />}
                          {formatShortDate(t.due_date)}
                        </span>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {data && data.total_pages > 1 && (
          <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
            <span>
              Page {data.page} of {data.total_pages} ({data.total} tasks)
            </span>
            <div className="flex items-center gap-1.5">
              <Button
                variant="secondary"
                size="sm"
                disabled={data.page <= 1}
                onClick={() => setParam('page', String(data.page - 1))}
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Prev
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={data.page >= data.total_pages}
                onClick={() => setParam('page', String(data.page + 1))}
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        )}
      </Card>

      <CreateTaskModal open={createOpen} onClose={() => setCreateOpen(false)} />
    </div>
  );
}
