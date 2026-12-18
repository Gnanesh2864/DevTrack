# Testing Guide

## Backend Test Suite (Pytest)

Tests run against isolated in-memory `mongomock` and `fakeredis` instances per test case, ensuring full PyMongo and Redis semantics without requiring external daemon processes or mutating developer databases.

Run command:
```bash
cd backend
.venv/bin/pytest -v
```

### Covered Scenarios (10 Tests)
1. `test_health_endpoint` — verifies `ok` health check with MongoDB & Redis connected.
2. `test_auth_register_login_refresh_logout` — registration, duplicate 409 check, invalid credentials 401, login cookies, missing CSRF rejection, refresh token rotation, `/me`, profile update, password change, logout.
3. `test_login_rate_limiting_with_redis` — enforces 429 + `Retry-After` after max failed attempts.
4. `test_protected_routes_require_auth` — verifies 401 on unauthenticated access.
5. `test_end_to_end_workspace_project_task_comment_dashboard_workflow` — full lifecycle across owner, member, and outsider (IDOR 403 check), RBAC enforcement, task creation/assignment/Kanban move, comments CRUD + author-only edits, search/filtering/pagination/regex escaping, dashboard Redis cache hit & mutation invalidation, activity feed, workspace summary cache, project archive, and workspace cascade delete.
6. `test_task_deletion_permissions` — member cannot delete another member's task; reporter can delete own.
7. `test_role_escalation_and_last_owner_protection` — admin cannot self-promote to owner; last owner cannot demote/remove self.
8. `test_project_members_and_task_sorting_and_overdue_filter` — project membership CRUD, priority sorting, overdue filter, label filter, task history endpoint.
9. `test_graceful_degradation_without_redis` — verifies app remains operational with `status=degraded` when Redis is disconnected.
10. `test_seed_script_idempotency` — verifies running `scripts.seed` twice creates identical counts (4 users, 18 tasks).

## Frontend Test Suite (Vitest + React Testing Library)

Run command:
```bash
cd frontend
npm test
```

### Covered Scenarios (8 Tests)
1. Login form client validation and API error banner rendering.
2. Demo credential quick-fill helper button.
3. Registration form password strength validation.
4. `ProtectedRoute` redirect to `/login` when unauthenticated.
5. `KanbanBoard` renders all 5 status columns, priority badge, identifier, and quick-add trigger callback.
6. `ErrorBanner` alert role and retry button callback.
7. `Skeleton` loading placeholder animation class.
8. `CreateTaskModal` empty-project guidance state.

## Production Frontend Verification

```bash
cd frontend
npm run build
```

Runs `tsc -b` strict TypeScript checking followed by `vite build` bundling.
