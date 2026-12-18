import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Archive, Calendar, FolderKanban, Plus, Trash2, Users } from 'lucide-react';
import { projectsApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import { useToast } from '../context/ToastContext';
import { PROJECT_STATUS_META, extractApiError, formatShortDate } from '../utils/format';
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Input,
  Modal,
  Select,
  Skeleton,
  Textarea,
} from '../components/ui';
import type { Project, ProjectStatus } from '../types';

export function ProjectsPage() {
  const { activeWorkspaceId, canManageWorkspace } = useWorkspace();
  const queryClient = useQueryClient();
  const toast = useToast();

  const [statusFilter, setStatusFilter] = useState<string>('');
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null);

  const [name, setName] = useState('');
  const [key, setKey] = useState('');
  const [description, setDescription] = useState('');
  const [status, setStatus] = useState<ProjectStatus>('active');
  const [startDate, setStartDate] = useState('');
  const [dueDate, setDueDate] = useState('');
  const [formError, setFormError] = useState<string | null>(null);

  const {
    data: projects = [],
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['projects', activeWorkspaceId, statusFilter],
    queryFn: () => projectsApi.list(activeWorkspaceId!, statusFilter || undefined),
    enabled: !!activeWorkspaceId,
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['projects'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    queryClient.invalidateQueries({ queryKey: ['workspaces'] });
  };

  const createMutation = useMutation({
    mutationFn: () =>
      projectsApi.create({
        workspace_id: activeWorkspaceId!,
        name: name.trim(),
        key: key.trim().toUpperCase() || undefined,
        description: description.trim(),
        status,
        start_date: startDate ? new Date(`${startDate}T00:00:00Z`).toISOString() : null,
        due_date: dueDate ? new Date(`${dueDate}T23:59:59Z`).toISOString() : null,
      }),
    onSuccess: (p) => {
      invalidate();
      toast.success(`Project "${p.name}" created`, `Key: ${p.key}`);
      setCreateOpen(false);
      setName('');
      setKey('');
      setDescription('');
      setStartDate('');
      setDueDate('');
    },
    onError: (err) => setFormError(extractApiError(err, 'Failed to create project')),
  });

  const archiveMutation = useMutation({
    mutationFn: (id: string) => projectsApi.archive(id),
    onSuccess: (p) => {
      invalidate();
      toast.success(`Archived "${p.name}"`);
    },
    onError: (err) => toast.error('Archive failed', extractApiError(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => projectsApi.remove(id),
    onSuccess: () => {
      invalidate();
      queryClient.invalidateQueries({ queryKey: ['tasks'] });
      toast.success('Project deleted');
      setDeleteTarget(null);
    },
    onError: (err) => toast.error('Delete failed', extractApiError(err)),
  });

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Projects</h1>
          <p className="text-sm text-slate-500">
            Track milestones, progress, and team assignments across your initiatives.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter projects by status"
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 shadow-xs focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All statuses</option>
            <option value="planning">Planning</option>
            <option value="active">Active</option>
            <option value="on_hold">On Hold</option>
            <option value="completed">Completed</option>
            <option value="archived">Archived</option>
          </select>
          {canManageWorkspace && (
            <Button onClick={() => { setFormError(null); setCreateOpen(true); }} disabled={!activeWorkspaceId}>
              <Plus className="h-4 w-4" />
              New Project
            </Button>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={extractApiError(error)} onRetry={() => refetch()} />}

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-48" />)}
        </div>
      ) : projects.length === 0 ? (
        <EmptyState
          icon={<FolderKanban className="h-5 w-5" />}
          title="No projects found"
          description={
            canManageWorkspace
              ? 'Create a project to organize tasks and launch a Kanban board.'
              : 'Ask a workspace owner or admin to create a project.'
          }
          action={
            canManageWorkspace && activeWorkspaceId ? (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="h-4 w-4" />
                Create Project
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {projects.map((p) => {
            const st = PROJECT_STATUS_META[p.status];
            return (
              <Card key={p.id} className="flex flex-col justify-between p-5 transition hover:border-indigo-200 hover:shadow-sm">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-indigo-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-indigo-700">
                        {p.key}
                      </span>
                      <Badge className={st.badgeClass}>{st.label}</Badge>
                    </div>
                    {canManageWorkspace && (
                      <div className="flex items-center gap-1">
                        {p.status !== 'archived' && (
                          <button
                            type="button"
                            onClick={() => archiveMutation.mutate(p.id)}
                            title="Archive project"
                            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                          >
                            <Archive className="h-3.5 w-3.5" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(p)}
                          title="Delete project"
                          className="rounded-lg p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    )}
                  </div>

                  <Link
                    to={`/projects/${p.id}`}
                    className="mt-3 block text-base font-semibold text-slate-900 hover:text-indigo-600"
                  >
                    {p.name}
                  </Link>
                  <p className="mt-1 line-clamp-2 min-h-[34px] text-xs leading-relaxed text-slate-500">
                    {p.description || 'No description added.'}
                  </p>

                  {/* Progress bar */}
                  <div className="mt-4">
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="text-slate-500">Progress</span>
                      <span className="font-semibold text-slate-800">
                        {p.completed_task_count}/{p.task_count} ({p.progress_percent}%)
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-indigo-600 transition-all duration-500"
                        style={{ width: `${p.progress_percent}%` }}
                      />
                    </div>
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                  <span className="inline-flex items-center gap-1">
                    <Users className="h-3.5 w-3.5 text-slate-400" />
                    {p.member_count} members
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="h-3.5 w-3.5 text-slate-400" />
                    {p.due_date ? formatShortDate(p.due_date) : 'No deadline'}
                  </span>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Project"
        subtitle="Set up a project key, timeline, and initial status."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (name.trim().length < 2) {
              setFormError('Project name must be at least 2 characters');
              return;
            }
            setFormError(null);
            createMutation.mutate();
          }}
          className="space-y-4"
        >
          {formError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {formError}
            </div>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <Input
                label="Project Name"
                placeholder="e.g. Mobile Checkout"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
            <Input
              label="Key (optional)"
              placeholder="MOB"
              maxLength={8}
              value={key}
              onChange={(e) => setKey(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ''))}
            />
          </div>
          <Textarea
            label="Description"
            rows={3}
            placeholder="Summarize project scope and goals..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <Select
            label="Status"
            value={status}
            onChange={(e) => setStatus(e.target.value as ProjectStatus)}
          >
            <option value="planning">Planning</option>
            <option value="active">Active</option>
            <option value="on_hold">On Hold</option>
            <option value="completed">Completed</option>
          </Select>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Input label="Start Date" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
            <Input label="Due Date" type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={createMutation.isPending}>
              Create Project
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        loading={deleteMutation.isPending}
        title={`Delete project "${deleteTarget?.name}"?`}
        description="All tasks, comments, and activity records inside this project will be permanently deleted."
      />
    </div>
  );
}
