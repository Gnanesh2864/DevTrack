import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  Calendar,
  KanbanSquare,
  Plus,
  Trash2,
  UserPlus,
  X,
} from 'lucide-react';
import { projectsApi, tasksApi, workspacesApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import { useToast } from '../context/ToastContext';
import {
  PROJECT_STATUS_META,
  TASK_PRIORITY_META,
  extractApiError,
  formatShortDate,
  getStatusMeta,
  toDateInputValue,
} from '../utils/format';
import {
  Avatar,
  Badge,
  Button,
  Card,
  ConfirmDialog,
  ErrorBanner,
  Input,
  Modal,
  Select,
  Skeleton,
  Textarea,
} from '../components/ui';
import { CreateTaskModal } from '../components/tasks/CreateTaskModal';
import type { ProjectStatus } from '../types';

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { canManageWorkspace } = useWorkspace();
  const toast = useToast();

  const [createTaskOpen, setCreateTaskOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [selectedUserId, setSelectedUserId] = useState('');

  const [editName, setEditName] = useState('');
  const [editDesc, setEditDesc] = useState('');
  const [editStatus, setEditStatus] = useState<ProjectStatus>('active');
  const [editStart, setEditStart] = useState('');
  const [editDue, setEditDue] = useState('');

  const {
    data: project,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['project', projectId],
    queryFn: () => projectsApi.get(projectId!),
    enabled: !!projectId,
  });

  const { data: members = [] } = useQuery({
    queryKey: ['project-members', projectId],
    queryFn: () => projectsApi.listMembers(projectId!),
    enabled: !!projectId,
  });

  const { data: wsMembers = [] } = useQuery({
    queryKey: ['workspace-members', project?.workspace_id],
    queryFn: () => workspacesApi.listMembers(project!.workspace_id),
    enabled: !!project?.workspace_id && canManageWorkspace,
  });

  const { data: taskData } = useQuery({
    queryKey: ['tasks', 'project', projectId],
    queryFn: () => tasksApi.list({ project_id: projectId, page_size: 50 }),
    enabled: !!projectId,
  });

  const updateMutation = useMutation({
    mutationFn: () =>
      projectsApi.update(projectId!, {
        name: editName.trim(),
        description: editDesc.trim(),
        status: editStatus,
        start_date: editStart ? new Date(`${editStart}T00:00:00Z`).toISOString() : null,
        due_date: editDue ? new Date(`${editDue}T23:59:59Z`).toISOString() : null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project', projectId] });
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
      toast.success('Project updated');
      setEditOpen(false);
    },
    onError: (err) => toast.error('Update failed', extractApiError(err)),
  });

  const addMemberMutation = useMutation({
    mutationFn: (userId: string) => projectsApi.addMember(projectId!, userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project-members', projectId] });
      queryClient.invalidateQueries({ queryKey: ['project', projectId] });
      setSelectedUserId('');
      toast.success('Member added to project');
    },
    onError: (err) => toast.error('Could not add member', extractApiError(err)),
  });

  const removeMemberMutation = useMutation({
    mutationFn: (userId: string) => projectsApi.removeMember(projectId!, userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project-members', projectId] });
      queryClient.invalidateQueries({ queryKey: ['project', projectId] });
      toast.success('Member removed');
    },
    onError: (err) => toast.error('Could not remove member', extractApiError(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: () => projectsApi.remove(projectId!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
      toast.success('Project deleted');
      navigate('/projects');
    },
    onError: (err) => toast.error('Delete failed', extractApiError(err)),
  });

  if (isLoading) return <Skeleton className="h-64 w-full" />;
  if (error || !project) {
    return <ErrorBanner message={extractApiError(error, 'Project not found')} onRetry={() => refetch()} />;
  }

  const st = PROJECT_STATUS_META[project.status];
  const assignedIds = new Set(members.map((m) => m.user.id));
  const availableMembers = wsMembers.filter((m) => !assignedIds.has(m.user.id));

  const openEdit = () => {
    setEditName(project.name);
    setEditDesc(project.description);
    setEditStatus(project.status);
    setEditStart(toDateInputValue(project.start_date));
    setEditDue(toDateInputValue(project.due_date));
    setEditOpen(true);
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/projects"
            className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-500 hover:bg-slate-50 hover:text-slate-900"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-indigo-50 px-2 py-0.5 font-mono text-xs font-semibold text-indigo-700">
                {project.key}
              </span>
              <h1 className="text-xl font-bold tracking-tight text-slate-900">{project.name}</h1>
              <Badge className={st.badgeClass}>{st.label}</Badge>
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              {project.description || 'No project description yet.'}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to={`/board?project_id=${project.id}`}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 shadow-xs hover:bg-slate-50"
          >
            <KanbanSquare className="h-3.5 w-3.5" />
            Kanban Board
          </Link>
          {canManageWorkspace && (
            <>
              <Button variant="secondary" size="sm" onClick={openEdit}>
                Edit
              </Button>
              <Button variant="danger" size="sm" onClick={() => setDeleteOpen(true)}>
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            </>
          )}
          <Button size="sm" onClick={() => setCreateTaskOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            Add Task
          </Button>
        </div>
      </div>

      {/* Summary Bar */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1.5">
              <Calendar className="h-3.5 w-3.5" />
              Start: <strong className="text-slate-700">{formatShortDate(project.start_date)}</strong>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Calendar className="h-3.5 w-3.5" />
              Due: <strong className="text-slate-700">{formatShortDate(project.due_date)}</strong>
            </span>
          </div>
          <div className="mb-1.5 flex items-center justify-between text-sm">
            <span className="font-medium text-slate-700">Overall Completion</span>
            <span className="font-bold text-indigo-600">{project.progress_percent}%</span>
          </div>
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full bg-indigo-600 transition-all duration-500"
              style={{ width: `${project.progress_percent}%` }}
            />
          </div>
          <p className="mt-2 text-xs text-slate-500">
            {project.completed_task_count} of {project.task_count} tasks completed
          </p>
        </Card>

        {/* Members */}
        <Card className="p-5">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">
            Project Team ({members.length})
          </h2>
          <div className="space-y-2">
            {members.map((m) => (
              <div key={m.id} className="flex items-center justify-between gap-2">
                <div className="flex min-w-0 items-center gap-2">
                  <Avatar name={m.user.full_name} color={m.user.avatar_color} size="sm" />
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-slate-900">{m.user.full_name}</p>
                    <p className="truncate text-[10px] text-slate-400">{m.user.email}</p>
                  </div>
                </div>
                {canManageWorkspace && (
                  <button
                    type="button"
                    onClick={() => removeMemberMutation.mutate(m.user.id)}
                    title="Remove from project"
                    className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            ))}
          </div>
          {canManageWorkspace && availableMembers.length > 0 && (
            <div className="mt-3 flex gap-1.5 border-t border-slate-100 pt-3">
              <select
                value={selectedUserId}
                onChange={(e) => setSelectedUserId(e.target.value)}
                className="h-8 min-w-0 flex-1 rounded-lg border border-slate-200 bg-white px-2 text-xs text-slate-700"
              >
                <option value="">Add member...</option>
                {availableMembers.map((m) => (
                  <option key={m.user.id} value={m.user.id}>
                    {m.user.full_name}
                  </option>
                ))}
              </select>
              <Button
                size="sm"
                variant="secondary"
                disabled={!selectedUserId}
                loading={addMemberMutation.isPending}
                onClick={() => selectedUserId && addMemberMutation.mutate(selectedUserId)}
              >
                <UserPlus className="h-3.5 w-3.5" />
              </Button>
            </div>
          )}
        </Card>
      </div>

      {/* Tasks Table */}
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-slate-900">
            Tasks ({taskData?.total ?? 0})
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50/80 text-xs text-slate-500">
              <tr>
                <th className="px-5 py-2.5 font-medium">Key</th>
                <th className="px-4 py-2.5 font-medium">Title</th>
                <th className="px-4 py-2.5 font-medium">Status</th>
                <th className="px-4 py-2.5 font-medium">Priority</th>
                <th className="px-4 py-2.5 font-medium">Assignee</th>
                <th className="px-5 py-2.5 font-medium">Due</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(taskData?.items ?? []).map((t) => {
                const sm = getStatusMeta(t.status);
                const pm = TASK_PRIORITY_META[t.priority];
                return (
                  <tr key={t.id} className="hover:bg-slate-50/60">
                    <td className="px-5 py-3 font-mono text-xs text-slate-500">{t.identifier}</td>
                    <td className="px-4 py-3">
                      <Link
                        to={`/tasks/${t.id}`}
                        className="font-medium text-slate-900 hover:text-indigo-600"
                      >
                        {t.title}
                      </Link>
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
                    <td className="px-5 py-3 text-xs text-slate-500">
                      <span className={t.is_overdue ? 'font-semibold text-rose-600' : ''}>
                        {formatShortDate(t.due_date)}
                      </span>
                    </td>
                  </tr>
                );
              })}
              {(taskData?.items ?? []).length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-xs text-slate-400">
                    No tasks in this project yet. Click &ldquo;Add Task&rdquo; to create one.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <CreateTaskModal
        open={createTaskOpen}
        onClose={() => setCreateTaskOpen(false)}
        defaultProjectId={project.id}
      />

      <Modal open={editOpen} onClose={() => setEditOpen(false)} title="Edit Project">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            updateMutation.mutate();
          }}
          className="space-y-4"
        >
          <Input label="Name" value={editName} onChange={(e) => setEditName(e.target.value)} required />
          <Textarea label="Description" rows={3} value={editDesc} onChange={(e) => setEditDesc(e.target.value)} />
          <Select
            label="Status"
            value={editStatus}
            onChange={(e) => setEditStatus(e.target.value as ProjectStatus)}
          >
            <option value="planning">Planning</option>
            <option value="active">Active</option>
            <option value="on_hold">On Hold</option>
            <option value="completed">Completed</option>
            <option value="archived">Archived</option>
          </Select>
          <div className="grid grid-cols-2 gap-3">
            <Input label="Start Date" type="date" value={editStart} onChange={(e) => setEditStart(e.target.value)} />
            <Input label="Due Date" type="date" value={editDue} onChange={(e) => setEditDue(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setEditOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={updateMutation.isPending}>
              Save Changes
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        onConfirm={() => deleteMutation.mutate()}
        loading={deleteMutation.isPending}
        title={`Delete "${project.name}"?`}
        description="This permanently deletes the project and all tasks, comments, and activity inside it."
      />
    </div>
  );
}
