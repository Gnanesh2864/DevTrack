import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Activity as ActivityIcon, ChevronLeft, ChevronRight } from 'lucide-react';
import { activitiesApi } from '../services/endpoints';
import { useWorkspace } from '../context/WorkspaceContext';
import { extractApiError, formatRelativeTime, formatShortDate } from '../utils/format';
import { Avatar, Button, Card, EmptyState, ErrorBanner, Skeleton } from '../components/ui';

export function ActivityPage() {
  const { activeWorkspace, activeWorkspaceId } = useWorkspace();
  const [page, setPage] = useState(1);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['activities', activeWorkspaceId, page],
    queryFn: () => activitiesApi.list({ workspace_id: activeWorkspaceId!, page, page_size: 20 }),
    enabled: !!activeWorkspaceId,
  });

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={<ActivityIcon className="h-5 w-5" />}
        title="No workspace selected"
        description="Choose a workspace to inspect its chronological activity feed."
      />
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900">Activity</h1>
        <p className="text-sm text-slate-500">
          Complete audit timeline of project, task, member, and comment events.
        </p>
      </div>

      {error && <ErrorBanner message={extractApiError(error)} onRetry={() => refetch()} />}

      <Card className="divide-y divide-slate-100">
        {isLoading ? (
          <div className="space-y-3 p-5">
            {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
          </div>
        ) : (data?.items ?? []).length === 0 ? (
          <div className="p-12 text-center text-xs text-slate-400">
            No activity recorded in this workspace yet.
          </div>
        ) : (
          data!.items.map((act) => (
            <div key={act.id} className="flex items-start gap-3 px-5 py-3.5 hover:bg-slate-50/60">
              <Avatar
                name={act.actor?.full_name || 'System'}
                color={act.actor?.avatar_color || '#64748b'}
                size="md"
              />
              <div className="min-w-0 flex-1">
                <p className="text-sm text-slate-700">
                  <span className="font-semibold text-slate-900">
                    {act.actor?.full_name || 'System'}
                  </span>{' '}
                  {act.message}
                  {act.task_id && act.task_identifier && (
                    <>
                      {' '}
                      <Link
                        to={`/tasks/${act.task_id}`}
                        className="rounded bg-indigo-50 px-1.5 py-0.5 font-mono text-[11px] font-medium text-indigo-700 hover:bg-indigo-100"
                      >
                        {act.task_identifier}
                      </Link>
                    </>
                  )}
                </p>
                <p className="mt-0.5 text-[11px] text-slate-400">
                  {formatRelativeTime(act.created_at)} · {formatShortDate(act.created_at)}
                </p>
              </div>
              <span className="hidden rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-500 sm:inline">
                {act.action}
              </span>
            </div>
          ))
        )}

        {data && data.total_pages > 1 && (
          <div className="flex items-center justify-between px-5 py-3 text-xs text-slate-500">
            <span>
              Page {data.page} of {data.total_pages} ({data.total} events)
            </span>
            <div className="flex items-center gap-1.5">
              <Button
                variant="secondary"
                size="sm"
                disabled={data.page <= 1}
                onClick={() => setPage((p) => p - 1)}
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Prev
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={data.page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
