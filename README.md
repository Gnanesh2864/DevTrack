# DevTrack — Team Task & Issue Management Platform

DevTrack is a full-stack team collaboration, task tracking, and sprint analytics application built with **React 19 + TypeScript**, **FastAPI**, **MongoDB**, and **Redis**. It combines the calm, keyboard-friendly workflows of Linear with the project organization and Kanban visibility of Jira and Trello.

---

## Features

- **Authentication & Security**: Argon2id password hashing, short-lived JWT access tokens (`15m`), rotated refresh tokens stored hashed in MongoDB via `HttpOnly` cookies, double-submit CSRF protection (`X-CSRF-Token`), Redis-backed login & API rate limiting, and security headers middleware.
- **Role-Based Access Control (RBAC)**: Strict backend-enforced `owner`, `admin`, and `member` permissions across workspaces, projects, tasks, and comments.
- **Workspaces & Teams**: Create, update, switch, and cascade-delete workspaces; search registered users and invite them with role assignments; protect against removing or demoting the last workspace owner.
- **Project Management**: Full project CRUD, unique project keys (`CORE`, `WEB`, `OPS`), archiving, start/due timelines, project-level team assignment, and completion percentages computed from live task counts.
- **Task & Issue Tracking**: Atomic sequential identifiers (`CORE-1`, `CORE-2`), assignee/reporter tracking, priorities (`low`, `medium`, `high`, `critical`), statuses (`backlog`, `todo`, `in_progress`, `in_review`, `done`), labels, due dates, overdue indicators, comments with author-only edit/delete, and activity history.
- **Interactive Kanban Board**: Drag-and-drop columns built with `@dnd-kit`, optimistic updates with rollback on API failure, inline quick-add per column, and project/priority filtering.
- **Backend Search, Filtering & Pagination**: Safe regex-escaped search over title/description/key, filtering by status/priority/assignee/project/label/overdue, sorting by created/updated/priority/due date, and server-side pagination backed by MongoDB indexes.
- **Redis Caching & Graceful Degradation**: Caches dashboard analytics, workspace summaries, and project reads with automatic invalidation on mutations. If Redis is temporarily unreachable, the app continues operating cleanly in logged degraded mode.
- **Analytics Dashboard**: Recharts visualizations (14-day Created vs Completed area chart, Status donut chart, Priority bar chart, Project progress bars), KPI counters, upcoming deadlines, recent activity, and a live Redis cache-hit badge.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS v4, React Router, TanStack Query, Axios, React Hook Form, Zod, Recharts, Lucide React, `@dnd-kit` |
| **Backend** | Python 3.12+ (tested on 3.14.5), FastAPI, Pydantic v2, PyMongo (official sync driver), PyJWT, `argon2-cffi`, Redis-py, Uvicorn |
| **Database & Cache** | MongoDB 7.0, Redis 7.4 |
| **Testing** | Pytest, HTTPX, `mongomock`, `fakeredis`, Vitest, React Testing Library |
| **DevOps** | Docker, Docker Compose, Nginx reverse proxy with SPA fallback |

---

## Architecture Overview

```mermaid
flowchart LR
    Browser["React 19 SPA (Vite / Nginx)"] -->|"Bearer JWT + HttpOnly Cookie + X-CSRF-Token"| API["FastAPI REST API (/api/v1)"]
    API --> Services["Service Layer (RBAC, Caching, Activity Logs)"]
    Services --> Repos["Repository Layer (PyMongo)"]
    Repos --> Mongo[("MongoDB 7.0")]
    Services --> Redis[("Redis 7.4 (Cache & Rate Limiting)")]
```

```
Browser (React SPA)
   │  HTTP / JSON + HttpOnly refresh cookie + X-CSRF-Token
   ▼
Nginx (prod Docker) / Vite proxy (dev)
   │  /api/v1/*
   ▼
FastAPI Backend (Routers → Services → Repositories)
   ├── MongoDB (users, workspaces, projects, tasks, comments, activities, refresh_tokens, counters)
   └── Redis   (dashboard/project/workspace caches, login & API rate limiting)
```

For full details, see:
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md)
- [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md)
- [`docs/TESTING.md`](docs/TESTING.md)
- [`docs/QUALITY_AUDIT.md`](docs/QUALITY_AUDIT.md)
- [`docs/SECURITY_AUDIT.md`](docs/SECURITY_AUDIT.md)
- [`docs/DEPLOYMENT_GUIDE.md`](docs/DEPLOYMENT_GUIDE.md)
- [`docs/FINAL_QA_REPORT.md`](docs/FINAL_QA_REPORT.md)
- [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md)

---

## Quick Start with Docker Compose

Prerequisites: **Docker Desktop** (or Docker Engine + Docker Compose v2).

```bash
cd devtrack
docker compose up --build
```

Once all health checks pass:
- **Frontend UI**: http://localhost:3000
- **Backend API**: http://localhost:8000/api/v1/health
- **Swagger Docs**: http://localhost:8000/docs

To load sample demo data (idempotent):

```bash
docker compose exec backend python -m scripts.seed
```

---

## Local Development (Without Docker)

### 1. Start MongoDB and Redis locally
Ensure MongoDB listens on `mongodb://localhost:27017` and Redis listens on `redis://localhost:6379/0`.

> **Tip**: For quick UI exploration without installing MongoDB, you can run the backend with `USE_IN_MEMORY_DB=true` (uses `mongomock` — **non-persistent local dev only**).

### 2. Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Optional: seed demo workspace, 3 projects, 4 users, and 18 tasks
ALLOW_DEMO_SEED=true python -m scripts.seed

# Start FastAPI dev server
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Frontend runs at http://localhost:5173 and proxies `/api` requests to `http://localhost:8000`.

---

## Demo Login Credentials (Local Development Only)

> **Security notice**: Never seed or use demo credentials in a production environment.

All demo accounts share password: `Password123!`

| Role | Email | Name |
| --- | --- | --- |
| Owner | `owner@devtrack.dev` | Alex Morgan |
| Admin | `admin@devtrack.dev` | Priya Nair |
| Member | `member@devtrack.dev` | Jordan Lee |
| Member | `backend@devtrack.dev` | Samira Patel |

---

## Running Tests

### Backend (Pytest)
```bash
cd backend
.venv/bin/pytest -v
```

### Frontend (Vitest + React Testing Library)
```bash
cd frontend
npm test
```

### Browser E2E (Playwright)
```bash
cd frontend
npm run test:e2e
# View HTML report:
npx playwright show-report
```

### Frontend Production Build
```bash
cd frontend
npm run build
```

---

## Screenshots

To capture updated screenshots after starting the stack:
1. Run `docker compose up --build` and seed demo data.
2. Open `http://localhost:3000` in Chrome/Edge.
3. Capture `Landing`, `Dashboard`, `Kanban Board`, `Task Detail`, and `Team Management` pages at `1440×900` and store them under `docs/screenshots/`.

---

## Project Structure

```text
devtrack/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # REST routers (auth, users, workspaces, members, projects, tasks, comments, activities, dashboard)
│   │   ├── core/            # config, security (Argon2id/JWT), dependencies, exceptions
│   │   ├── database/        # MongoDB & Redis lifecycle managers
│   │   ├── middleware/      # Security headers, request ID, API rate limiter
│   │   ├── models/          # Domain enums & constants
│   │   ├── repositories/    # Pure MongoDB data access layer
│   │   ├── schemas/         # Pydantic v2 request/response schemas
│   │   ├── services/        # Business logic, RBAC, caching, activity logging
│   │   ├── utils/           # ObjectId helpers, slugify, regex escaping
│   │   └── main.py          # FastAPI app factory & lifespan
│   ├── scripts/seed.py      # Idempotent demo data seed script
│   ├── tests/               # Pytest integration & unit suite
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/      # ui primitives, kanban board, task creation modal
│   │   ├── context/         # AuthContext, WorkspaceContext, ToastContext
│   │   ├── layouts/         # AppLayout (sidebar, topbar, workspace switcher)
│   │   ├── pages/           # All 14+ application pages
│   │   ├── routes/          # ProtectedRoute guard
│   │   ├── services/        # Axios instance with silent refresh + API modules
│   │   ├── types/           # TypeScript domain interfaces
│   │   ├── utils/           # Formatting & error extraction helpers
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── tests/               # Vitest & React Testing Library specs
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── .env.example
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API_DOCUMENTATION.md
│   ├── DATABASE_SCHEMA.md
│   └── TESTING.md
├── docker-compose.yml
├── LICENSE
└── README.md
```

---

## Troubleshooting

- **Redis unavailable warning**: DevTrack logs degraded mode and continues running without Redis cache. Check `redis-cli ping` or `docker compose logs redis`.
- **CORS / cookie refresh issues**: Ensure `CORS_ORIGINS` includes the exact frontend origin and `COOKIE_SECURE=false` for local HTTP development (`true` behind HTTPS in production).
- **MongoDB connection failure**: Verify `MONGODB_URI` is reachable and port `27017` is not occupied.
- **429 Too Many Requests during login**: Redis login rate limiting blocks repeated failures (`LOGIN_RATE_LIMIT_MAX_ATTEMPTS`). Wait for `Retry-After` seconds or flush `rl:login:*` keys in local Redis.
