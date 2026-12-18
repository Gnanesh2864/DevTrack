import type { ProjectStatus, TaskPriority, TaskStatus, WorkspaceRole } from '../types';

export const TASK_STATUS_COLUMNS: {
  id: TaskStatus;
  label: string;
  dotColor: string;
  badgeBg: string;
  badgeText: string;
}[] = [
  { id: 'backlog', label: 'Backlog', dotColor: 'bg-slate-400', badgeBg: 'bg-slate-100', badgeText: 'text-slate-700' },
  { id: 'todo', label: 'Todo', dotColor: 'bg-sky-500', badgeBg: 'bg-sky-50', badgeText: 'text-sky-700' },
  { id: 'in_progress', label: 'In Progress', dotColor: 'bg-amber-500', badgeBg: 'bg-amber-50', badgeText: 'text-amber-700' },
  { id: 'in_review', label: 'In Review', dotColor: 'bg-violet-500', badgeBg: 'bg-violet-50', badgeText: 'text-violet-700' },
  { id: 'done', label: 'Done', dotColor: 'bg-emerald-500', badgeBg: 'bg-emerald-50', badgeText: 'text-emerald-700' },
];

export const TASK_PRIORITY_META: Record<
  TaskPriority,
  { label: string; badgeClass: string; dotClass: string; color: string }
> = {
  low: { label: 'Low', badgeClass: 'bg-slate-100 text-slate-600 ring-slate-200', dotClass: 'bg-slate-400', color: '#94a3b8' },
  medium: { label: 'Medium', badgeClass: 'bg-indigo-50 text-indigo-700 ring-indigo-200', dotClass: 'bg-indigo-500', color: '#6366f1' },
  high: { label: 'High', badgeClass: 'bg-amber-50 text-amber-700 ring-amber-200', dotClass: 'bg-amber-500', color: '#f59e0b' },
  critical: { label: 'Critical', badgeClass: 'bg-rose-50 text-rose-700 ring-rose-200', dotClass: 'bg-rose-500', color: '#f43f5e' },
};

export const PROJECT_STATUS_META: Record<
  ProjectStatus,
  { label: string; badgeClass: string }
> = {
  planning: { label: 'Planning', badgeClass: 'bg-sky-50 text-sky-700 ring-sky-200' },
  active: { label: 'Active', badgeClass: 'bg-emerald-50 text-emerald-700 ring-emerald-200' },
  on_hold: { label: 'On Hold', badgeClass: 'bg-amber-50 text-amber-700 ring-amber-200' },
  completed: { label: 'Completed', badgeClass: 'bg-indigo-50 text-indigo-700 ring-indigo-200' },
  archived: { label: 'Archived', badgeClass: 'bg-slate-100 text-slate-600 ring-slate-200' },
};

export const ROLE_META: Record<WorkspaceRole, { label: string; badgeClass: string }> = {
  owner: { label: 'Owner', badgeClass: 'bg-indigo-50 text-indigo-700 ring-indigo-200' },
  admin: { label: 'Admin', badgeClass: 'bg-cyan-50 text-cyan-700 ring-cyan-200' },
  member: { label: 'Member', badgeClass: 'bg-slate-100 text-slate-700 ring-slate-200' },
};

export function getStatusMeta(status: TaskStatus) {
  return TASK_STATUS_COLUMNS.find((c) => c.id === status) ?? TASK_STATUS_COLUMNS[0];
}

export function getInitials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
}

export function formatShortDate(iso?: string | null): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

export function formatRelativeTime(iso: string): string {
  const date = new Date(iso);
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return 'just now';
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.floor(diffHr / 24);
  if (diffDay < 30) return `${diffDay}d ago`;
  return formatShortDate(iso);
}

export function toDateInputValue(iso?: string | null): string {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return date.toISOString().slice(0, 10);
}

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(' ');
}

export function extractApiError(error: unknown, fallback = 'Something went wrong. Please try again.'): string {
  if (error && typeof error === 'object') {
    const err = error as {
      response?: { data?: { error?: { message?: string; details?: unknown }; detail?: string } };
      message?: string;
    };
    const apiMsg = err.response?.data?.error?.message;
    if (apiMsg) return apiMsg;
    if (typeof err.response?.data?.detail === 'string') return err.response.data.detail;
    if (err.message) return err.message;
  }
  return fallback;
}
