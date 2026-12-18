import { useEffect, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Database, Lock, Server, ShieldCheck, Zap } from 'lucide-react';
import { authApi, workspacesApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import { useToast } from '../context/ToastContext';
import { cn, extractApiError } from '../utils/format';
import { Badge, Button, Card, Input, Textarea } from '../components/ui';

export function SettingsPage() {
  const { activeWorkspace, canManageWorkspace, refetchWorkspaces } = useWorkspace();
  const toast = useToast();

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwError, setPwError] = useState<string | null>(null);

  const [wsName, setWsName] = useState(activeWorkspace?.name || '');
  const [wsDesc, setWsDesc] = useState(activeWorkspace?.description || '');

  useEffect(() => {
    setWsName(activeWorkspace?.name || '');
    setWsDesc(activeWorkspace?.description || '');
  }, [activeWorkspace?.id, activeWorkspace?.name, activeWorkspace?.description]);

  const { data: health, refetch: refetchHealth } = useQuery({
    queryKey: ['health'],
    queryFn: authApi.health,
  });

  const passwordMutation = useMutation({
    mutationFn: () =>
      authApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    onSuccess: (res) => {
      setCurrentPassword('');
      setNewPassword('');
      setPwError(null);
      toast.success('Password changed', res.message);
    },
    onError: (err) => setPwError(extractApiError(err, 'Password change failed')),
  });

  const wsUpdateMutation = useMutation({
    mutationFn: () =>
      workspacesApi.update(activeWorkspace!.id, {
        name: wsName.trim(),
        description: wsDesc.trim(),
      }),
    onSuccess: async () => {
      await refetchWorkspaces();
      toast.success('Workspace settings saved');
    },
    onError: (err) => toast.error('Update failed', extractApiError(err)),
  });

  return (
    <div className="mx-auto max-w-2xl space-y-6 animate-fade-in">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900">Settings</h1>
        <p className="text-sm text-slate-500">
          Security preferences, workspace settings, and live backend health status.
        </p>
      </div>

      {/* Password Change */}
      <Card className="p-6">
        <div className="mb-4 flex items-center gap-2">
          <Lock className="h-4 w-4 text-slate-500" />
          <h2 className="text-sm font-semibold text-slate-900">Change Password</h2>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setPwError(null);
            if (newPassword.length < 8 || !/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
              setPwError('New password must be at least 8 characters and include a letter and a number');
              return;
            }
            passwordMutation.mutate();
          }}
          className="space-y-4"
        >
          {pwError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {pwError}
            </div>
          )}
          <Input
            label="Current Password"
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
          />
          <Input
            label="New Password"
            type="password"
            placeholder="Min. 8 characters with letters & numbers"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
          <div className="flex justify-end">
            <Button type="submit" loading={passwordMutation.isPending}>
              Update Password
            </Button>
          </div>
        </form>
      </Card>

      {/* Workspace Settings */}
      {activeWorkspace && canManageWorkspace && (
        <Card className="p-6">
          <div className="mb-4 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-slate-500" />
            <h2 className="text-sm font-semibold text-slate-900">Workspace Settings</h2>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              wsUpdateMutation.mutate();
            }}
            className="space-y-4"
          >
            <Input
              label="Workspace Name"
              value={wsName}
              onChange={(e) => setWsName(e.target.value)}
              required
            />
            <Textarea
              label="Description"
              rows={3}
              value={wsDesc}
              onChange={(e) => setWsDesc(e.target.value)}
            />
            <div className="flex justify-end">
              <Button type="submit" loading={wsUpdateMutation.isPending}>
                Save Workspace
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* System Health */}
      <Card className="p-6">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Server className="h-4 w-4 text-slate-500" />
            <h2 className="text-sm font-semibold text-slate-900">System Health</h2>
          </div>
          <Button variant="secondary" size="sm" onClick={() => refetchHealth()}>
            Refresh
          </Button>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50 px-4 py-3">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-700">
              <Database className="h-4 w-4 text-slate-500" />
              MongoDB
            </div>
            <Badge
              className={cn(
                health?.mongodb === 'connected'
                  ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                  : 'bg-rose-50 text-rose-700 ring-rose-200'
              )}
            >
              {health?.mongodb || 'checking...'}
            </Badge>
          </div>
          <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50 px-4 py-3">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-700">
              <Zap className="h-4 w-4 text-slate-500" />
              Redis Cache
            </div>
            <Badge
              className={cn(
                health?.redis === 'connected'
                  ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                  : 'bg-amber-50 text-amber-700 ring-amber-200'
              )}
            >
              {health?.redis || 'checking...'}
            </Badge>
          </div>
        </div>
      </Card>
    </div>
  );
}
