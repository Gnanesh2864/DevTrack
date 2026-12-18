import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Trash2, UserPlus, Users } from 'lucide-react';
import { authApi, workspacesApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { ROLE_META, extractApiError, formatShortDate } from '../utils/format';
import {
  Avatar,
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
} from '../components/ui';
import type { WorkspaceMember, WorkspaceRole } from '../types';

export function TeamPage() {
  const { activeWorkspace, activeWorkspaceId, canManageWorkspace, isOwner } = useWorkspace();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const toast = useToast();

  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<WorkspaceRole>('member');
  const [inviteError, setInviteError] = useState<string | null>(null);
  const [removeTarget, setRemoveTarget] = useState<WorkspaceMember | null>(null);

  const { data: members = [], isLoading, error, refetch } = useQuery({
    queryKey: ['workspace-members', activeWorkspaceId],
    queryFn: () => workspacesApi.listMembers(activeWorkspaceId!),
    enabled: !!activeWorkspaceId,
  });

  const { data: searchMatches = [] } = useQuery({
    queryKey: ['user-search', inviteEmail],
    queryFn: () => authApi.searchUsers(inviteEmail),
    enabled: inviteOpen && inviteEmail.trim().length >= 2,
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['workspace-members', activeWorkspaceId] });
    queryClient.invalidateQueries({ queryKey: ['workspaces'] });
  };

  const inviteMutation = useMutation({
    mutationFn: () =>
      workspacesApi.addMember(activeWorkspaceId!, {
        email: inviteEmail.trim().toLowerCase(),
        role: inviteRole,
      }),
    onSuccess: (m) => {
      invalidate();
      toast.success('Member added', `${m.user.full_name} joined as ${m.role}`);
      setInviteOpen(false);
      setInviteEmail('');
      setInviteRole('member');
    },
    onError: (err) => setInviteError(extractApiError(err, 'Could not add member')),
  });

  const roleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: WorkspaceRole }) =>
      workspacesApi.updateMemberRole(activeWorkspaceId!, userId, role),
    onSuccess: () => {
      invalidate();
      toast.success('Role updated');
    },
    onError: (err) => toast.error('Role update failed', extractApiError(err)),
  });

  const removeMutation = useMutation({
    mutationFn: (userId: string) => workspacesApi.removeMember(activeWorkspaceId!, userId),
    onSuccess: () => {
      invalidate();
      toast.success('Member removed');
      setRemoveTarget(null);
    },
    onError: (err) => toast.error('Could not remove member', extractApiError(err)),
  });

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={<Users className="h-5 w-5" />}
        title="No workspace selected"
        description="Select or create a workspace to manage team members and roles."
      />
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Team</h1>
          <p className="text-sm text-slate-500">
            Manage members and role-based permissions in{' '}
            <span className="font-medium text-slate-700">{activeWorkspace.name}</span>.
          </p>
        </div>
        {canManageWorkspace && (
          <Button onClick={() => { setInviteError(null); setInviteOpen(true); }}>
            <UserPlus className="h-4 w-4" />
            Invite Member
          </Button>
        )}
      </div>

      {error && <ErrorBanner message={extractApiError(error)} onRetry={() => refetch()} />}

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50/80 text-xs text-slate-500">
              <tr>
                <th className="px-5 py-3 font-medium">Member</th>
                <th className="px-4 py-3 font-medium">Title</th>
                <th className="px-4 py-3 font-medium">Role</th>
                <th className="px-4 py-3 font-medium">Joined</th>
                <th className="px-5 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {isLoading ? (
                Array.from({ length: 3 }).map((_, i) => (
                  <tr key={i}>
                    <td colSpan={5} className="px-5 py-3">
                      <Skeleton className="h-8 w-full" />
                    </td>
                  </tr>
                ))
              ) : (
                members.map((m) => {
                  const roleMeta = ROLE_META[m.role];
                  const canChangeRole =
                    canManageWorkspace && (isOwner || m.role !== 'owner');
                  const canRemove =
                    (canManageWorkspace && (isOwner || m.role !== 'owner')) ||
                    m.user.id === user?.id;

                  return (
                    <tr key={m.id} className="hover:bg-slate-50/60">
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-3">
                          <Avatar name={m.user.full_name} color={m.user.avatar_color} size="md" />
                          <div>
                            <p className="font-medium text-slate-900">
                              {m.user.full_name}{' '}
                              {m.user.id === user?.id && (
                                <span className="text-[11px] font-normal text-slate-400">(you)</span>
                              )}
                            </p>
                            <p className="text-xs text-slate-500">{m.user.email}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        {m.user.job_title || '—'}
                      </td>
                      <td className="px-4 py-3">
                        {canChangeRole ? (
                          <select
                            value={m.role}
                            onChange={(e) =>
                              roleMutation.mutate({
                                userId: m.user.id,
                                role: e.target.value as WorkspaceRole,
                              })
                            }
                            aria-label={`Change role for ${m.user.full_name}`}
                            className="h-8 rounded-lg border border-slate-200 bg-white px-2 text-xs font-medium text-slate-700"
                          >
                            <option value="member">Member</option>
                            <option value="admin">Admin</option>
                            {isOwner && <option value="owner">Owner</option>}
                          </select>
                        ) : (
                          <Badge className={roleMeta.badgeClass}>{roleMeta.label}</Badge>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500">
                        {formatShortDate(m.joined_at)}
                      </td>
                      <td className="px-5 py-3 text-right">
                        {canRemove && (
                          <button
                            type="button"
                            onClick={() => setRemoveTarget(m)}
                            title="Remove member"
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        title="Invite Team Member"
        subtitle="Add an existing registered DevTrack user to this workspace."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setInviteError(null);
            inviteMutation.mutate();
          }}
          className="space-y-4"
        >
          {inviteError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {inviteError}
            </div>
          )}
          <div>
            <Input
              label="Email address"
              type="email"
              placeholder="teammate@company.com"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              required
            />
            {searchMatches.length > 0 && (
              <div className="mt-1.5 divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
                {searchMatches.map((u) => (
                  <button
                    key={u.id}
                    type="button"
                    onClick={() => setInviteEmail(u.email)}
                    className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs hover:bg-slate-50"
                  >
                    <Avatar name={u.full_name} color={u.avatar_color} size="xs" />
                    <span className="font-medium text-slate-800">{u.full_name}</span>
                    <span className="text-slate-400">{u.email}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
          <Select
            label="Role"
            value={inviteRole}
            onChange={(e) => setInviteRole(e.target.value as WorkspaceRole)}
          >
            <option value="member">Member (tasks, comments, board)</option>
            <option value="admin">Admin (projects, team members)</option>
            {isOwner && <option value="owner">Owner (full workspace control)</option>}
          </Select>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setInviteOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={inviteMutation.isPending}>
              Add Member
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={!!removeTarget}
        onClose={() => setRemoveTarget(null)}
        onConfirm={() => removeTarget && removeMutation.mutate(removeTarget.user.id)}
        loading={removeMutation.isPending}
        title={`Remove ${removeTarget?.user.full_name}?`}
        description="They will lose access to this workspace and its projects immediately."
        confirmLabel="Remove"
      />
    </div>
  );
}
