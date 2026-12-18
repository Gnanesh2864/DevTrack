# DevTrack Quality Assurance Audit Report

This document summarizes findings, root causes, and fixes from the second-stage engineering, browser E2E, accessibility, performance, and infrastructure audit of DevTrack.

---

## 1. Real Bugs & Issues Found and Fixed

| Severity | Area | Finding | Fix Applied |
| --- | --- | --- | --- |
| **Critical** | Database / Multi-Tenancy | `tasks.identifier` had a global unique index (`idx_tasks_identifier_unique`). Creating `REL-1` or `CORE-1` in a second workspace caused HTTP `500` (`DuplicateKeyError`). | Replaced with compound unique index `idx_tasks_ws_identifier_unique` on `{ workspace_id: 1, identifier: 1 }` and added regression test `test_multi_tenant_task_identifiers_isolated_per_workspace`. |
| **High** | Auth / React StrictMode | Concurrent or StrictMode double-mounted `POST /auth/refresh` requests rotated the refresh token on call 1 and triggered false refresh-token reuse revocation on call 2, logging the user out on reload. | Added in-flight promise deduplication (`restoreSessionOnce`) in `AuthContext.tsx` so double-mounts reuse the same refresh call safely. |
| **High** | Frontend Accessibility | `Input`, `Textarea`, and `Select` components only set `htmlFor`/`id` when `id` or `name` was explicitly passed, breaking screen-reader label association (and Playwright `getByLabel`) on several modals and forms. | Added React `useId()` fallback inside all three form primitives in `frontend/src/components/ui/index.tsx`. |
| **Medium** | Redis Cache Invalidation | `ProjectService.get` cached project detail under `project:{project_id}`, which was **not** invalidated when a workspace member was removed (causing stale `member_count`). | Scoped project detail cache key under `projects:ws:{workspace_id}:detail:{project_id}` so `invalidate_workspace_caches` purges it via `SCAN` pattern automatically. |
| **Medium** | Backend Filtering | `GET /tasks?overdue=true&status=done` could return completed tasks with past due dates as overdue. Invalid `status`/`priority` filter values were not explicitly validated. | Updated `TaskService.list_tasks` to exclude `done` whenever `overdue=true` and raise `422` for invalid status/priority enum values. |
| **Medium** | Kanban Ordering | `TaskService.move` stored the raw client `data.position` (e.g., `99`) instead of the clamped destination column index. | `TaskRepository.shift_positions_for_move` now returns the clamped zero-based index, which `TaskService.move` persists. |
| **Medium** | Frontend Workspace Switching | Switching workspaces while on `/board?project_id=...` or `/tasks?project_id=...` kept stale foreign project IDs in the URL, risking `403 Forbidden` responses. `SettingsPage` also failed to sync `wsName`/`wsDesc` on workspace change. | Added `useEffect` cleanup in `KanbanPage.tsx` and `TasksPage.tsx` to strip stale query params, and synced `SettingsPage.tsx` inputs when `activeWorkspace` changes. |
| **Low** | UX & Polish | Missing favicon caused `/favicon.ico` `404` console error on every page; workspace switcher dropdown lacked outside-click/Escape dismissal; 5th Kanban column slightly clipped at `1440px`; Recharts pie chart animated slowly mid-render. | Added `frontend/public/favicon.svg`, outside-click + `Escape` handling in `AppLayout.tsx`, responsive `lg:min-w-0 lg:flex-1` columns in `KanbanBoard.tsx`, `isAnimationActive={false}` on charts, and immediate `setQueryData` on `TaskDetailPage` updates. |
| **Low** | Comment Editing | Users could click Save on a whitespace-only comment edit in `TaskDetailPage`. | Disabled Save button and added early return when trimmed edit text is empty. |

---

## 2. Performance Optimizations

- **Route-level Code Splitting**: Converted all 15 pages in `App.tsx` to `React.lazy()` wrapped in `<Suspense>`.
- **Rollup Vendor Chunking**: Configured `manualChunks` (`vendor-react`, `vendor-query`, `vendor-charts`, `vendor-dnd`, `vendor-forms`) in `vite.config.ts`.
  - **Initial app bundle before**: `1,145.30 kB` (`339.79 kB` gzip) with Vite chunk-size warning.
  - **Main app shell after**: **`252.35 kB` (`78.35 kB` gzip)** — **78% reduction**, zero Vite warnings!
- **MongoDB Indexing**: Added `idx_tasks_ws_priority_rank` on `{ workspace_id: 1, priority_rank: -1 }` and replaced the global task key index with `{ workspace_id: 1, identifier: 1 }`.
- **Optimistic / Instant UI Cache Updates**: `TaskDetailPage` updates `['task', taskId]` immediately on mutation success so rapid consecutive edits remain race-free.

---

## 3. Infrastructure & Browser Verification

- **Real MongoDB / Redis / Docker**: **Not available on this host machine** (`docker`, `mongod`, and `redis-server` are not installed). Therefore:
  - Backend automated tests used `mongomock` and `fakeredis` (**not** reported as real daemon tests).
  - Exact verification commands are provided in [`DEPLOYMENT_GUIDE.md`](DEPLOYMENT_GUIDE.md).
  - GitHub Actions CI ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)) spins up **real MongoDB 7.0 and Redis 7.4 service containers** and runs `pytest`, idempotent seeding, frontend checks, and `docker compose build`.
- **Real Browser E2E (Playwright + Google Chrome)**: Executed 3 comprehensive specs covering landing, dashboard charts, Kanban board, search/filter, task detail, team page, settings health badges, full register → workspace → project → create task → drag-and-drop → assign → priority → status → reload persistence → comment → dashboard stats → logout → protected route redirect → 404 page, plus desktop (`1440×900`), tablet (`768×1024`), and mobile (`390×844`) screenshots under `docs/screenshots/`.
