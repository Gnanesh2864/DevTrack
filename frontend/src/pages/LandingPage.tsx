import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Database,
  KanbanSquare,
  ShieldCheck,
  Zap,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const FEATURES = [
  {
    icon: KanbanSquare,
    title: 'Interactive Kanban Boards',
    description:
      'Drag and drop issues across Backlog, Todo, In Progress, In Review, and Done with instant MongoDB persistence.',
  },
  {
    icon: BarChart3,
    title: 'Real-Time Analytics',
    description:
      'Track completion velocity, priority distribution, overdue risk, and project progress directly from live database aggregations.',
  },
  {
    icon: Zap,
    title: 'Redis Caching & Speed',
    description:
      'Frequently accessed dashboards and summaries are served from Redis with automatic invalidation on every mutation.',
  },
  {
    icon: ShieldCheck,
    title: 'Role-Based Security',
    description:
      'Owner, Admin, and Member permissions enforced on the FastAPI backend alongside Argon2id hashing, CSRF, and rate limiting.',
  },
  {
    icon: Database,
    title: 'Structured Search & Filters',
    description:
      'Server-side MongoDB indexing powers fast search, multi-facet filtering, priority sorting, and pagination at scale.',
  },
  {
    icon: CheckCircle2,
    title: 'Comments & Audit Trail',
    description:
      'Collaborate directly on issues with author-scoped comment editing and a chronological activity log for every workspace event.',
  },
];

export function LandingPage() {
  const { isAuthenticated } = useAuth();

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Header */}
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
              <KanbanSquare className="h-4.5 w-4.5" />
            </div>
            <span className="text-base font-bold tracking-tight">DevTrack</span>
          </Link>
          <div className="flex items-center gap-2.5">
            {isAuthenticated ? (
              <Link
                to="/dashboard"
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-indigo-600 px-4 text-sm font-medium text-white shadow-sm transition hover:bg-indigo-700"
              >
                Open Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="inline-flex h-9 items-center rounded-lg px-3.5 text-sm font-medium text-slate-700 transition hover:bg-slate-100"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-indigo-600 px-4 text-sm font-medium text-white shadow-sm transition hover:bg-indigo-700"
                >
                  Get started
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="mx-auto max-w-6xl px-4 pt-16 pb-14 sm:px-6 sm:pt-24 sm:pb-20">
        <div className="mx-auto max-w-3xl text-center">
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
            <Zap className="h-3.5 w-3.5" />
            FastAPI · MongoDB · Redis · React 19
          </div>
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-6xl">
            Ship software faster with{' '}
            <span className="bg-gradient-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">
              calm issue tracking
            </span>
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
            DevTrack brings workspaces, projects, Kanban boards, role-based permissions, comments,
            and live sprint analytics together in one fast, self-hostable engineering platform.
          </p>
          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link
              to="/register"
              className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-6 text-sm font-semibold text-white shadow-md shadow-indigo-600/20 transition hover:bg-indigo-700 sm:w-auto"
            >
              Start free workspace
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/login"
              className="inline-flex h-11 w-full items-center justify-center rounded-xl border border-slate-200 bg-white px-6 text-sm font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 sm:w-auto"
            >
              Sign in with demo account
            </Link>
          </div>
        </div>

        {/* Stylized Board Preview Card */}
        <div className="mt-14 overflow-hidden rounded-2xl border border-slate-200/90 bg-white p-4 shadow-xl shadow-slate-900/5 sm:p-6">
          <div className="mb-4 flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
              <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
              <span className="ml-2 font-mono text-xs text-slate-400">
                acme-product-engineering / board
              </span>
            </div>
            <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700">
              Redis Cache Active
            </span>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {[
              {
                title: 'Todo',
                dot: 'bg-sky-500',
                items: [
                  { id: 'CORE-5', text: 'Login rate limiting via Redis', tag: 'High' },
                  { id: 'WEB-5', text: 'Polish empty states & skeletons', tag: 'Low' },
                ],
              },
              {
                title: 'In Progress',
                dot: 'bg-amber-500',
                items: [
                  { id: 'CORE-4', text: 'Compound MongoDB task indexes', tag: 'High' },
                  { id: 'WEB-3', text: 'Recharts analytics dashboard', tag: 'High' },
                ],
              },
              {
                title: 'Done',
                dot: 'bg-emerald-500',
                items: [
                  { id: 'CORE-1', text: 'Argon2id password hashing', tag: 'Critical' },
                  { id: 'WEB-2', text: 'Interactive Kanban drag-and-drop', tag: 'Critical' },
                ],
              },
            ].map((col) => (
              <div key={col.title} className="rounded-xl bg-slate-50 p-3">
                <div className="mb-2.5 flex items-center gap-2">
                  <span className={`h-2 w-2 rounded-full ${col.dot}`} />
                  <span className="text-xs font-semibold text-slate-700">{col.title}</span>
                </div>
                <div className="space-y-2">
                  {col.items.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-lg border border-slate-200/80 bg-white p-3 shadow-2xs"
                    >
                      <div className="mb-1 flex items-center justify-between">
                        <span className="font-mono text-[10px] text-slate-400">{item.id}</span>
                        <span className="rounded-full bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700">
                          {item.tag}
                        </span>
                      </div>
                      <p className="text-xs font-medium text-slate-800">{item.text}</p>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Feature Grid */}
      <section className="border-t border-slate-200/80 bg-white py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mb-12 text-center">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Engineered for modern product teams
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Clean layered architecture from MongoDB indexes to React Query optimistic UI.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, description }) => (
              <div
                key={title}
                className="rounded-2xl border border-slate-200/80 bg-slate-50/50 p-6 transition hover:border-indigo-200 hover:bg-white hover:shadow-sm"
              >
                <div className="mb-3.5 flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200/80 bg-slate-50 py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 text-xs text-slate-500 sm:flex-row sm:px-6">
          <p>DevTrack — Open-source Team Task &amp; Issue Management Platform</p>
          <div className="flex items-center gap-4">
            <Link to="/login" className="hover:text-slate-800">
              Sign in
            </Link>
            <Link to="/register" className="hover:text-slate-800">
              Create account
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
