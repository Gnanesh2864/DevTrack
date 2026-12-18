# Architecture Guide

## Overview

DevTrack follows a strict layered architecture with clear separation between HTTP transport, business logic, data access, and caching.

```text
HTTP Request
   │
   ▼
Middleware (SecurityHeaders → RateLimit → CORS)
   │
   ▼
API Router (FastAPI + Pydantic validation + Auth dependency)
   │
   ▼
Service Layer (RBAC checks, domain rules, activity logging, Redis caching)
   │
   ├── Repository Layer (PyMongo queries & atomic operations)
   │      └── MongoDB
   └── RedisManager (JSON cache, SCAN invalidation, fixed-window rate limits)
```

## Key Design Decisions

1. **Synchronous PyMongo Driver**: Chosen explicitly for stability on Python 3.12–3.14. FastAPI executes synchronous `def` route handlers in an AnyIO thread pool, avoiding event-loop blocking and keeping the driver surface official and straightforward.
2. **Double-Token Authentication + CSRF Double-Submit**:
   - Access tokens are short-lived JWTs (`15m`) kept only in memory on the frontend (not `localStorage`).
   - Refresh tokens (`7d`) are stored as SHA-256 hashes in MongoDB (`refresh_tokens` with TTL index) and transmitted via an `HttpOnly`, `SameSite=Lax` cookie scoped to `/api/v1/auth`.
   - Every `/auth/refresh` call rotates the refresh token and verifies `X-CSRF-Token` matches the readable `devtrack_csrf` cookie.
3. **Repository + Service Separation**: Route handlers never construct MongoDB queries or enforce complex RBAC inline. This makes business logic testable and prevents accidental IDOR vulnerabilities.
4. **Atomic Task Identifiers**: Each project has an atomic sequence counter in MongoDB (`counters` collection using `find_one_and_update` with `$inc`), guaranteeing collision-free keys such as `CORE-1`, `CORE-2`, even under concurrent creation.
5. **Kanban Drag-and-Drop Persistence**: Uses `@dnd-kit/core` and `@dnd-kit/sortable`. The UI applies an optimistic React Query cache update for instant feedback, sends `PATCH /api/v1/tasks/{id}/move`, and rolls back cleanly if the backend rejects the request.

## Redis Caching Strategy

| Key Pattern | TTL | Populated By | Invalidated By |
| --- | --- | --- | --- |
| `ws:summary:{workspace_id}` | 120s | `GET /workspaces/{id}/summary` | Workspace, project, member, or task mutations |
| `dashboard:{workspace_id}:{user_id}` | 60s | `GET /dashboard/overview` | Project, task, or comment mutations |
| `projects:ws:{workspace_id}:{status}` | 60s | `GET /projects?workspace_id=...` | Project or task mutations |
| `project:{project_id}` | 60s | `GET /projects/{id}` | Project or task mutations |
| `rl:login:{ip}:{email}` | 300s | `POST /auth/login` | Cleared on successful login or window expiry |
| `rl:api:{ip}` | 60s | `RateLimitMiddleware` | Automatic TTL expiry |

Pattern invalidation uses `SCAN` (`scan_iter`) rather than blocking `KEYS`. If Redis becomes unreachable, `RedisManager` logs a warning, marks `/api/v1/health` as `degraded`, bypasses cache reads/writes, and uses a process-local fallback for rate limiting so the API remains available.

## Security Controls & Documented Limitations

Implemented controls:
- Argon2id password hashing with transparent rehash detection.
- Uniform error handler avoiding stack-trace leakage.
- Regex escaping (`re.escape`) on search queries to mitigate ReDoS and NoSQL regex injection.
- Backend RBAC and membership checks on every scoped endpoint.
- Explicit Pydantic schemas preventing mass assignment.
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, HSTS in production).

Remaining limitations to address before internet-facing production deployment:
- Email verification, password reset emails, and workspace invite emails require an external SMTP/email provider (intentionally omitted to keep the project free and self-contained).
- In-memory rate-limit fallback when Redis is down is single-process only and resets on restart.
- File attachments are not enabled in this version; add virus scanning and object storage if enabling uploads.
- Production deployments must set `COOKIE_SECURE=true`, run behind TLS, rotate strong random `JWT_SECRET_KEY` values, and disable `ALLOW_DEMO_SEED`.
