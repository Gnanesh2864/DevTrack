import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowLeft,
  Clock,
  MessageSquare,
  Pencil,
  Send,
  Trash2,
} from 'lucide-react';
import { commentsApi, tasksApi, workspacesApi } from '../services/endpoints';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';
import { useToast } from '../context/ToastContext';
import {
  extractApiError,
  formatRelativeTime,
  formatShortDate,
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
  Select,
  Skeleton,
  Textarea,
} from '../components/ui';
import type { TaskPriority, TaskStatus } from '../types';

export function TaskDetailPage() {
  const { taskId } = useParams<{ taskId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { canManageWorkspace } = useWorkspace();
  const toast = useToast();

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [labelsText, setLabelsText] = useState('');
  const [dueDate, setDueDate] = useState('');
  const [newComment, setNewComment] = useState('');
  const [editingCommentId, setEditingCommentId] = useState<string | null>(null);
  const [editingCommentText, setEditingCommentText] = useState('');
  const [deleteOpen, setDeleteOpen] = useState(false);

  const { data: task, isLoading, error, refetch } = useQuery({
    queryKey: ['task', taskId],
    queryFn: () => tasksApi.get(taskId!),
    enabled: !!taskId,
  });

  const { data: comments = [] } = useQuery({
    queryKey: ['comments', taskId],
    queryFn: () => commentsApi.list(taskId!),
    enabled: !!taskId,
  });

  const { data: historyData } = useQuery({
    queryKey: ['task-history', taskId],
    queryFn: () => tasksApi.history(taskId!),
    enabled: !!taskId,
  });

  const { data: members = [] } = useQuery({
    queryKey: ['workspace-members', task?.workspace_id],
    queryFn: () => workspacesApi.listMembers(task!.workspace_id),
    enabled: !!task?.workspace_id,
  });

  useEffect(() => {
    if (task) {
      setTitle(task.title);
      setDescription(task.description);
      setLabelsText(task.labels.join(', '));
      setDueDate(toDateInputValue(task.due_date));
    }
  }, [task]);

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['task', taskId] });
    queryClient.invalidateQueries({ queryKey: ['task-history', taskId] });
    queryClient.invalidateQueries({ queryKey: ['tasks'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    queryClient.invalidateQueries({ queryKey: ['projects'] });
    queryClient.invalidateQueries({ queryKey: ['activities'] });
  };

  const updateMutation = useMutation({
    mutationFn: (payload: Parameters<typeof tasksApi.update>[1]) =>
      tasksApi.update(taskId!, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(['task', taskId], updated);
      invalidateAll();
      toast.success('Task updated');
    },
    onError: (err) => toast.error('Update failed', extractApiError(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: () => tasksApi.remove(taskId!),
    onSuccess: () => {
      invalidateAll();
      toast.success('Task deleted');
      navigate('/board');
    },
    onError: (err) => toast.error('Delete failed', extractApiError(err)),
  });

  const addCommentMutation = useMutation({
    mutationFn: (content: string) => commentsApi.add(taskId!, content),
    onSuccess: () => {
      setNewComment('');
      queryClient.invalidateQueries({ queryKey: ['comments', taskId] });
      invalidateAll();
      toast.success('Comment posted');
    },
    onError: (err) => toast.error('Could not post comment', extractApiError(err)),
  });

  const editCommentMutation = useMutation({
    mutationFn: ({ id, content }: { id: string; content: string }) =>
      commentsApi.update(id, content),
    onSuccess: () => {
      setEditingCommentId(null);
      setEditingCommentText('');
      queryClient.invalidateQueries({ queryKey: ['comments', taskId] });
      toast.success('Comment updated');
    },
    onError: (err) => toast.error('Could not update comment', extractApiError(err)),
  });

  const deleteCommentMutation = useMutation({
    mutationFn: (id: string) => commentsApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['comments', taskId] });
      invalidateAll();
      toast.success('Comment deleted');
    },
    onError: (err) => toast.error('Could not delete comment', extractApiError(err)),
  });

  if (isLoading) return <Skeleton className="h-96 w-full" />;
  if (error || !task) {
    return <ErrorBanner message={extractApiError(error, 'Task not found')} onRetry={() => refetch()} />;
  }

  const canDeleteTask = canManageWorkspace || task.reporter?.id === user?.id;

  const handleSaveDetails = (e: React.FormEvent) => {
    e.preventDefault();
    if (title.trim().length < 2) {
      toast.error('Title must be at least 2 characters');
      return;
    }
    const labels = labelsText
      .split(',')
      .map((l) => l.trim().toLowerCase())
      .filter(Boolean);
    updateMutation.mutate({
      title: title.trim(),
      description: description.trim(),
      labels,
      ...(dueDate
        ? { due_date: new Date(`${dueDate}T23:59:59Z`).toISOString() }
        : { clear_due_date: true }),
    });
  };

  return (
    <div className="space-y-5 animate-fade-in">
      {/* Top Breadcrumb */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-500 hover:bg-slate-50 hover:text-slate-900"
            aria-label="Go back"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>
          <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-700">
            {task.identifier}
          </span>
          {task.project_name && (
            <Link
              to={`/projects/${task.project_id}`}
              className="text-xs font-medium text-indigo-600 hover:underline"
            >
              {task.project_name}
            </Link>
          )}
          {task.is_overdue && (
            <Badge className="bg-rose-50 text-rose-700 ring-rose-200">
              <AlertTriangle className="h-3 w-3" />
              Overdue
            </Badge>
          )}
        </div>
        {canDeleteTask && (
          <Button variant="danger" size="sm" onClick={() => setDeleteOpen(true)}>
            <Trash2 className="h-3.5 w-3.5" />
            Delete Task
          </Button>
        )}
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Main Column */}
        <div className="space-y-5 lg:col-span-2">
          <Card className="p-5">
            <form onSubmit={handleSaveDetails} className="space-y-4">
              <Input
                label="Title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
              />
              <Textarea
                label="Description"
                rows={5}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe this task in detail..."
              />
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Input
                  label="Labels (comma-separated)"
                  value={labelsText}
                  onChange={(e) => setLabelsText(e.target.value)}
                  placeholder="backend, security, v2"
                />
                <Input
                  label="Due Date"
                  type="date"
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                />
              </div>
              <div className="flex justify-end">
                <Button type="submit" loading={updateMutation.isPending}>
                  Save Changes
                </Button>
              </div>
            </form>
          </Card>

          {/* Comments */}
          <Card className="p-5">
            <div className="mb-4 flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-slate-500" />
              <h2 className="text-sm font-semibold text-slate-900">
                Comments ({comments.length})
              </h2>
            </div>

            <div className="space-y-4">
              {comments.map((comment) => {
                const isAuthor = comment.author.id === user?.id;
                const isEditing = editingCommentId === comment.id;
                return (
                  <div key={comment.id} className="flex gap-3">
                    <Avatar
                      name={comment.author.full_name}
                      color={comment.author.avatar_color}
                      size="md"
                    />
                    <div className="min-w-0 flex-1 rounded-xl border border-slate-200/80 bg-slate-50/70 p-3">
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-semibold text-slate-900">
                            {comment.author.full_name}
                          </span>
                          <span className="text-[11px] text-slate-400">
                            {formatRelativeTime(comment.created_at)}
                          </span>
                          {comment.is_edited && (
                            <span className="text-[10px] text-slate-400">(edited)</span>
                          )}
                        </div>
                        {isAuthor && !isEditing && (
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => {
                                setEditingCommentId(comment.id);
                                setEditingCommentText(comment.content);
                              }}
                              className="rounded p-1 text-slate-400 hover:bg-white hover:text-slate-700"
                              aria-label="Edit comment"
                            >
                              <Pencil className="h-3 w-3" />
                            </button>
                            <button
                              type="button"
                              onClick={() => deleteCommentMutation.mutate(comment.id)}
                              className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                              aria-label="Delete comment"
                            >
                              <Trash2 className="h-3 w-3" />
                            </button>
                          </div>
                        )}
                      </div>

                      {isEditing ? (
                        <div className="space-y-2">
                          <textarea
                            rows={2}
                            value={editingCommentText}
                            onChange={(e) => setEditingCommentText(e.target.value)}
                            className="w-full rounded-lg border border-slate-200 bg-white p-2 text-xs focus:border-indigo-500 focus:outline-none"
                          />
                          <div className="flex justify-end gap-1.5">
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => setEditingCommentId(null)}
                            >
                              Cancel
                            </Button>
                            <Button
                              size="sm"
                              loading={editCommentMutation.isPending}
                              disabled={!editingCommentText.trim()}
                              onClick={() => {
                                if (!editingCommentText.trim()) return;
                                editCommentMutation.mutate({
                                  id: comment.id,
                                  content: editingCommentText.trim(),
                                });
                              }}
                            >
                              Save
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                          {comment.content}
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}

              {comments.length === 0 && (
                <p className="py-4 text-center text-xs text-slate-400">
                  No comments yet. Start the discussion below.
                </p>
              )}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!newComment.trim()) return;
                addCommentMutation.mutate(newComment.trim());
              }}
              className="mt-4 flex flex-col gap-2 border-t border-slate-100 pt-4 sm:flex-row"
            >
              <input
                type="text"
                value={newComment}
                onChange={(e) => setNewComment(e.target.value)}
                placeholder="Write a comment..."
                className="h-9 flex-1 rounded-lg border border-slate-200 bg-white px-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
              <Button type="submit" loading={addCommentMutation.isPending} disabled={!newComment.trim()}>
                <Send className="h-3.5 w-3.5" />
                Comment
              </Button>
            </form>
          </Card>
        </div>

        {/* Metadata Sidebar */}
        <div className="space-y-5">
          <Card className="space-y-4 p-5">
            <h2 className="text-sm font-semibold text-slate-900">Details</h2>

            <Select
              label="Status"
              value={task.status}
              onChange={(e) => updateMutation.mutate({ status: e.target.value as TaskStatus })}
            >
              <option value="backlog">Backlog</option>
              <option value="todo">Todo</option>
              <option value="in_progress">In Progress</option>
              <option value="in_review">In Review</option>
              <option value="done">Done</option>
            </Select>

            <Select
              label="Priority"
              value={task.priority}
              onChange={(e) => updateMutation.mutate({ priority: e.target.value as TaskPriority })}
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </Select>

            <Select
              label="Assignee"
              value={task.assignee?.id || ''}
              onChange={(e) =>
                e.target.value
                  ? updateMutation.mutate({ assignee_id: e.target.value })
                  : updateMutation.mutate({ clear_assignee: true })
              }
            >
              <option value="">Unassigned</option>
              {members.map((m) => (
                <option key={m.user.id} value={m.user.id}>
                  {m.user.full_name}
                </option>
              ))}
            </Select>

            <div className="space-y-2 border-t border-slate-100 pt-3 text-xs text-slate-500">
              <div className="flex items-center justify-between">
                <span>Reporter</span>
                <span className="font-medium text-slate-800">{task.reporter?.full_name || '—'}</span>
              </div>
              <div className="flex items-center justify-between">
                <span>Created</span>
                <span>{formatShortDate(task.created_at)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span>Updated</span>
                <span>{formatRelativeTime(task.updated_at)}</span>
              </div>
              {task.completed_at && (
                <div className="flex items-center justify-between">
                  <span>Completed</span>
                  <span className="text-emerald-600">{formatShortDate(task.completed_at)}</span>
                </div>
              )}
            </div>
          </Card>

          {/* Activity History */}
          <Card className="p-5">
            <div className="mb-3 flex items-center gap-2">
              <Clock className="h-4 w-4 text-slate-500" />
              <h2 className="text-sm font-semibold text-slate-900">Activity History</h2>
            </div>
            <div className="space-y-3">
              {(historyData?.items ?? []).map((act) => (
                <div key={act.id} className="border-l-2 border-slate-200 pl-3">
                  <p className="text-xs leading-snug text-slate-700">
                    <span className="font-medium text-slate-900">
                      {act.actor?.full_name || 'System'}
                    </span>{' '}
                    {act.message}
                  </p>
                  <p className="mt-0.5 text-[10px] text-slate-400">
                    {formatRelativeTime(act.created_at)}
                  </p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        onConfirm={() => deleteMutation.mutate()}
        loading={deleteMutation.isPending}
        title={`Delete ${task.identifier}?`}
        description="This permanently removes the task along with its comments and history."
      />
    </div>
  );
}
