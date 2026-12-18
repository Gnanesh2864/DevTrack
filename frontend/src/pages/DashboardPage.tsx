import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  FolderKanban,
  Layers,
  ListTodo,
  UserCheck,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { dashboardApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import {
  PROJECT_STATUS_META,
  TASK_PRIORITY_META,
  cn,
  extractApiError,
  formatRelativeTime,
  formatShortDate,
} from '../utils/format';
import { Avatar, Badge, Card, EmptyState, ErrorBanner, Skeleton } from '../components/ui';

const STATUS_COLORS: Record<string, string> = {
  backlog: '#94a3b8',
  todo: '#0ea5e9',
  in_progress: '#f59e0b',
  in_review: '#8b5cf6',
  done: '#10b981',
};

const PRIORITY_COLORS: Record<string, string> = {
  low: '#94a3b8',
  medium: '#6366f1',
  high: '#f59e0b',
  critical: '#f43f5e',
};

export function DashboardPage() {
  const { activeWorkspace, activeWorkspaceId, isLoading: wsLoading } = useWorkspace();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard', activeWorkspaceId],
    queryFn: () => dashboardApi.overview(activeWorkspaceId!),
    enabled: !!activeWorkspaceId,
  });

  if (wsLoading) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-8 w-56" />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
      </div>
    );
  }

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={<Layers className="h-5 w-5" />}
        title="No workspace yet"
        description="Create your first workspace to unlock projects, Kanban boards, and real-time analytics."
        action={
          <Link
            to="/workspaces"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-indigo-600 px-4 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Create workspace
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        }
      />
    );
  }

  if (error) {
    return <ErrorBanner message={extractApiError(error)} onRetry={() => refetch()} />;
  }

  const kpis = [
    { label: 'Projects', value: data?.total_projects ?? 0, icon: FolderKanban, tint: 'text-indigo-600 bg-indigo-50' },
    { label: 'Total Tasks', value: data?.total_tasks ?? 0, icon: ListTodo, tint: 'text-slate-700 bg-slate-100' },
    { label: 'Completed', value: data?.completed_tasks ?? 0, icon: CheckCircle2, tint: 'text-emerald-600 bg-emerald-50' },
    { label: 'In Progress', value: data?.in_progress_tasks ?? 0, icon: Clock, tint: 'text-amber-600 bg-amber-50' },
    { label: 'Overdue', value: data?.overdue_tasks ?? 0, icon: AlertTriangle, tint: 'text-rose-600 bg-rose-50' },
    { label: 'Assigned to Me', value: data?.assigned_to_me ?? 0, icon: UserCheck, tint: 'text-sky-600 bg-sky-50' },
  ];

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500">
            Live overview for <span className="font-medium text-slate-700">{activeWorkspace.name}</span>
          </p>
        </div>
        <div className="flex items-center gap-2">
          {data && (
            <Badge
              className={
                data.cache_hit
                  ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                  : 'bg-slate-100 text-slate-600 ring-slate-200'
              }
            >
              <Zap className="h-3 w-3" />
              {data.cache_hit ? 'Redis cache hit' : 'Fresh aggregation'}
            </Badge>
          )}
          <Link
            to="/board"
            className="inline-flex h-8.5 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 shadow-xs hover:bg-slate-50"
          >
            Open Kanban Board
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 xl:grid-cols-6">
        {isLoading
          ? Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-24" />)
          : kpis.map(({ label, value, icon: Icon, tint }) => (
              <Card key={label} className="p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500">{label}</span>
                  <span className={cn('flex h-7 w-7 items-center justify-center rounded-lg', tint)}>
                    <Icon className="h-3.5 w-3.5" />
                  </span>
                </div>
                <p className="mt-2.5 text-2xl font-bold tracking-tight text-slate-900">{value}</p>
              </Card>
            ))}
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Completion Trend */}
        <Card className="p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">14-Day Task Activity</h2>
              <p className="text-xs text-slate-500">Tasks created vs completed over time</p>
            </div>
          </div>
          <div className="h-64 w-full">
            {isLoading ? (
              <Skeleton className="h-full w-full" />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data?.completion_trend ?? []}>
                  <defs>
                    <linearGradient id="createdFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.22} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="completedFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.22} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: 12,
                      borderColor: '#e2e8f0',
                      fontSize: 12,
                      boxShadow: '0 8px 24px rgba(15, 23, 42, 0.08)',
                    }}
                  />
                  <Area isAnimationActive={false} type="monotone" dataKey="created" name="Created" stroke="#6366f1" strokeWidth={2} fill="url(#createdFill)" />
                  <Area isAnimationActive={false} type="monotone" dataKey="completed" name="Completed" stroke="#10b981" strokeWidth={2} fill="url(#completedFill)" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>

        {/* Status Distribution */}
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">Tasks by Status</h2>
          <p className="mb-3 text-xs text-slate-500">Current workflow distribution</p>
          <div className="h-52 w-full">
            {isLoading ? (
              <Skeleton className="h-full w-full" />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    isAnimationActive={false}
                    data={(data?.status_distribution ?? []).filter((d) => d.value > 0)}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={48}
                    outerRadius={76}
                    paddingAngle={3}
                  >
                    {(data?.status_distribution ?? [])
                      .filter((d) => d.value > 0)
                      .map((entry) => (
                        <Cell key={entry.key} fill={STATUS_COLORS[entry.key] || '#6366f1'} />
                      ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ borderRadius: 10, borderColor: '#e2e8f0', fontSize: 12 }}
                  />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
          <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1.5">
            {(data?.status_distribution ?? []).map((item) => (
              <div key={item.key} className="flex items-center justify-between text-xs">
                <span className="flex items-center gap-1.5 text-slate-600">
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: STATUS_COLORS[item.key] }}
                  />
                  {item.name}
                </span>
                <span className="font-semibold text-slate-800">{item.value}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Priority Distribution */}
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">Tasks by Priority</h2>
          <p className="mb-4 text-xs text-slate-500">Breakdown across severity tiers</p>
          <div className="h-56 w-full">
            {isLoading ? (
              <Skeleton className="h-full w-full" />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.priority_distribution ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={{ borderRadius: 10, borderColor: '#e2e8f0', fontSize: 12 }} />
                  <Bar isAnimationActive={false} dataKey="value" name="Tasks" radius={[8, 8, 0, 0]} maxBarSize={48}>
                    {(data?.priority_distribution ?? []).map((entry) => (
                      <Cell key={entry.key} fill={PRIORITY_COLORS[entry.key] || '#6366f1'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>

        {/* Project Progress */}
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Project Progress</h2>
              <p className="text-xs text-slate-500">Completion rate per project</p>
            </div>
            <Link to="/projects" className="text-xs font-medium text-indigo-600 hover:text-indigo-700">
              View all
            </Link>
          </div>
          {isLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-12" />)}
            </div>
          ) : (data?.project_progress ?? []).length === 0 ? (
            <p className="py-10 text-center text-xs text-slate-400">No projects in this workspace yet.</p>
          ) : (
            <div className="space-y-4">
              {data!.project_progress.map((proj) => {
                const st = PROJECT_STATUS_META[proj.status];
                return (
                  <div key={proj.id}>
                    <div className="mb-1.5 flex items-center justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-600">
                          {proj.key}
                        </span>
                        <Link
                          to={`/projects/${proj.id}`}
                          className="truncate text-sm font-medium text-slate-900 hover:text-indigo-600"
                        >
                          {proj.name}
                        </Link>
                        <Badge className={st.badgeClass}>{st.label}</Badge>
                      </div>
                      <span className="shrink-0 text-xs font-semibold text-slate-700">
                        {proj.completed_tasks}/{proj.total_tasks} ({proj.progress_percent}%)
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-indigo-600 transition-all duration-500"
                        style={{ width: `${proj.progress_percent}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      </div>

      {/* Bottom Lists */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Upcoming Deadlines */}
        <Card className="p-5">
          <div className="mb-3.5 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Upcoming Deadlines</h2>
            <Link to="/tasks?sort_by=due_date&sort_dir=asc" className="text-xs font-medium text-indigo-600 hover:text-indigo-700">
              View tasks
            </Link>
          </div>
          {(data?.upcoming_deadlines ?? []).length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-400">No upcoming task deadlines.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {data!.upcoming_deadlines.map((t) => (
                <Link
                  key={t.id}
                  to={`/tasks/${t.id}`}
                  className="flex items-center justify-between gap-3 py-2.5 transition hover:bg-slate-50/70"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-slate-400">{t.identifier}</span>
                      <span className="truncate text-sm font-medium text-slate-800">{t.title}</span>
                    </div>
                    <div className="mt-0.5 flex items-center gap-2">
                      <Badge className={TASK_PRIORITY_META[t.priority].badgeClass}>
                        {TASK_PRIORITY_META[t.priority].label}
                      </Badge>
                      <span
                        className={cn(
                          'text-[11px] font-medium',
                          t.is_overdue ? 'text-rose-600' : 'text-slate-500'
                        )}
                      >
                        {t.is_overdue ? 'Overdue · ' : ''}
                        {formatShortDate(t.due_date)}
                      </span>
                    </div>
                  </div>
                  {t.assignee && (
                    <Avatar name={t.assignee.full_name} color={t.assignee.avatar_color} size="sm" />
                  )}
                </Link>
              ))}
            </div>
          )}
        </Card>

        {/* Recent Activity */}
        <Card className="p-5">
          <div className="mb-3.5 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Recent Activity</h2>
            <Link to="/activity" className="text-xs font-medium text-indigo-600 hover:text-indigo-700">
              Full log
            </Link>
          </div>
          {(data?.recent_activity ?? []).length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-400">No recent activity recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {data!.recent_activity.map((act) => (
                <div key={act.id} className="flex items-start gap-2.5">
                  <Avatar
                    name={act.actor?.full_name || 'System'}
                    color={act.actor?.avatar_color || '#64748b'}
                    size="sm"
                    className="mt-0.5"
                  />
                  <div className="min-w-0 flex-1">
                    <p className="text-xs leading-relaxed text-slate-700">
                      <span className="font-semibold text-slate-900">
                        {act.actor?.full_name || 'System'}
                      </span>{' '}
                      {act.message}
                    </p>
                    <p className="text-[11px] text-slate-400">{formatRelativeTime(act.created_at)}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
