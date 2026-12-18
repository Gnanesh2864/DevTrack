import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Check, FolderKanban, Layers, Pencil, Plus, Trash2, Users } from 'lucide-react';
import { workspacesApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import { useToast } from '../context/ToastContext';
import { ROLE_META, cn, extractApiError, formatShortDate } from '../utils/format';
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  Input,
  Modal,
  Skeleton,
  Textarea,
} from '../components/ui';
import type { Workspace } from '../types';

export function WorkspacesPage() {
  const { workspaces, activeWorkspaceId, setActiveWorkspaceId, isLoading, refetchWorkspaces } =
    useWorkspace();
  const queryClient = useQueryClient();
  const toast = useToast();

  const [createOpen, setCreateOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<Workspace | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Workspace | null>(null);

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [formError, setFormError] = useState<string | null>(null);

  const openCreate = () => {
    setName('');
    setDescription('');
    setFormError(null);
    setCreateOpen(true);
  };

  const openEdit = (ws: Workspace) => {
    setName(ws.name);
    setDescription(ws.description);
    setFormError(null);
    setEditTarget(ws);
  };

  const createMutation = useMutation({
    mutationFn: () => workspacesApi.create({ name: name.trim(), description: description.trim() }),
    onSuccess: async (ws) => {
      await refetchWorkspaces();
      setActiveWorkspaceId(ws.id);
      queryClient.invalidateQueries({ queryKey: ['workspaces'] });
      toast.success('Workspace created', ws.name);
      setCreateOpen(false);
    },
    onError: (err) => setFormError(extractApiError(err, 'Failed to create workspace')),
  });

  const updateMutation = useMutation({
    mutationFn: () =>
      workspacesApi.update(editTarget!.id, {
        name: name.trim(),
        description: description.trim(),
      }),
    onSuccess: async (ws) => {
      await refetchWorkspaces();
      toast.success('Workspace updated', ws.name);
      setEditTarget(null);
    },
    onError: (err) => setFormError(extractApiError(err, 'Failed to update workspace')),
  });

  const deleteMutation = useMutation({
    mutationFn: () => workspacesApi.remove(deleteTarget!.id),
    onSuccess: async () => {
      await refetchWorkspaces();
      queryClient.invalidateQueries();
      toast.success('Workspace deleted');
      setDeleteTarget(null);
    },
    onError: (err) => toast.error('Delete failed', extractApiError(err)),
  });

  const handleCreateSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (name.trim().length < 2) {
      setFormError('Workspace name must be at least 2 characters');
      return;
    }
    setFormError(null);
    createMutation.mutate();
  };

  const handleEditSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (name.trim().length < 2) {
      setFormError('Workspace name must be at least 2 characters');
      return;
    }
    setFormError(null);
    updateMutation.mutate();
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Workspaces</h1>
          <p className="text-sm text-slate-500">
            Organize teams, projects, and role-based permissions by workspace.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" />
          New Workspace
        </Button>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-44" />)}
        </div>
      ) : workspaces.length === 0 ? (
        <EmptyState
          icon={<Layers className="h-5 w-5" />}
          title="No workspaces yet"
          description="Create a workspace to start inviting teammates and tracking engineering work."
          action={
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Create first workspace
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {workspaces.map((ws) => {
            const isActive = ws.id === activeWorkspaceId;
            const roleMeta = ROLE_META[ws.current_user_role];
            const canEdit =
              ws.current_user_role === 'owner' || ws.current_user_role === 'admin';
            const canDelete = ws.current_user_role === 'owner';

            return (
              <Card
                key={ws.id}
                className={cn(
                  'flex flex-col justify-between p-5 transition',
                  isActive && 'border-indigo-400 ring-2 ring-indigo-500/15'
                )}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <h2 className="truncate text-base font-semibold text-slate-900">{ws.name}</h2>
                      <p className="font-mono text-[11px] text-slate-400">/{ws.slug}</p>
                    </div>
                    <Badge className={roleMeta.badgeClass}>{roleMeta.label}</Badge>
                  </div>
                  <p className="mt-3 line-clamp-2 min-h-[36px] text-xs leading-relaxed text-slate-600">
                    {ws.description || 'No description provided.'}
                  </p>
                  <div className="mt-4 flex items-center gap-4 text-xs text-slate-500">
                    <span className="inline-flex items-center gap-1.5">
                      <FolderKanban className="h-3.5 w-3.5 text-slate-400" />
                      {ws.project_count} projects
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <Users className="h-3.5 w-3.5 text-slate-400" />
                      {ws.member_count} members
                    </span>
                  </div>
                </div>

                <div className="mt-5 flex items-center justify-between gap-2 border-t border-slate-100 pt-3.5">
                  <span className="text-[11px] text-slate-400">
                    Created {formatShortDate(ws.created_at)}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {isActive ? (
                      <span className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700">
                        <Check className="h-3.5 w-3.5" />
                        Active
                      </span>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          setActiveWorkspaceId(ws.id);
                          toast.info(`Switched to ${ws.name}`);
                        }}
                      >
                        Switch
                      </Button>
                    )}
                    {canEdit && (
                      <button
                        type="button"
                        onClick={() => openEdit(ws)}
                        title="Edit workspace"
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                    )}
                    {canDelete && (
                      <button
                        type="button"
                        onClick={() => setDeleteTarget(ws)}
                        title="Delete workspace"
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Create Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Workspace"
        subtitle="A workspace groups projects, tasks, and team members."
      >
        <form onSubmit={handleCreateSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {formError}
            </div>
          )}
          <Input
            label="Workspace Name"
            placeholder="e.g. Acme Engineering"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <Textarea
            label="Description"
            rows={3}
            placeholder="What does this team build or maintain?"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={createMutation.isPending}>
              Create Workspace
            </Button>
          </div>
        </form>
      </Modal>

      {/* Edit Modal */}
      <Modal
        open={!!editTarget}
        onClose={() => setEditTarget(null)}
        title="Edit Workspace"
      >
        <form onSubmit={handleEditSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {formError}
            </div>
          )}
          <Input
            label="Workspace Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <Textarea
            label="Description"
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setEditTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" loading={updateMutation.isPending}>
              Save Changes
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteMutation.mutate()}
        loading={deleteMutation.isPending}
        title={`Delete "${deleteTarget?.name}"?`}
        description="This permanently removes the workspace, all its projects, tasks, comments, and activity logs. This action cannot be undone."
      />
    </div>
  );
}
