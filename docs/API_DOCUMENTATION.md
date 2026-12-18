# API Documentation

Base URL: `/api/v1`

Interactive Swagger UI is served by FastAPI at `/docs` (and ReDoc at `/redoc`).

## Error Format

All errors return a consistent envelope:

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You do not have permission to perform this action",
    "details": null
  }
}
```

## Health

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | No | Checks MongoDB and Redis connectivity (`ok` or `degraded`). |

## Authentication (`/auth`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/auth/register` | No | Register a new account and issue access token + refresh/CSRF cookies. |
| `POST` | `/auth/login` | No | Authenticate with Redis rate limiting. |
| `POST` | `/auth/refresh` | Cookie + `X-CSRF-Token` | Rotate refresh token and issue a fresh access token. |
| `POST` | `/auth/logout` | Cookie | Revoke refresh token and clear auth cookies. |
| `GET` | `/auth/me` | Bearer JWT | Return current authenticated user. |

## Users (`/users`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/users/me` | Bearer JWT | Get profile details. |
| `PATCH` | `/users/me` | Bearer JWT | Update `full_name`, `job_title`, `avatar_color`. |
| `POST` | `/users/me/change-password` | Bearer JWT | Change password and revoke all existing refresh tokens. |
| `GET` | `/users/search?q=&limit=10` | Bearer JWT | Search active users by name or email for workspace invites. |

## Workspaces (`/workspaces`)

| Method | Endpoint | Min Role | Description |
| --- | --- | --- | --- |
| `GET` | `/workspaces` | User | List workspaces the current user belongs to. |
| `POST` | `/workspaces` | User | Create a workspace (creator becomes `owner`). |
| `GET` | `/workspaces/{id}` | Member | Get workspace details. |
| `PATCH` | `/workspaces/{id}` | Admin | Update workspace name/description. |
| `DELETE` | `/workspaces/{id}` | Owner | Cascade delete workspace and nested resources. |
| `GET` | `/workspaces/{id}/summary` | Member | Cached workspace metrics summary. |

## Members (`/members`)

| Method | Endpoint | Min Role | Description |
| --- | --- | --- | --- |
| `GET` | `/members/workspaces/{workspace_id}` | Member | List workspace members. |
| `POST` | `/members/workspaces/{workspace_id}` | Admin | Add existing user by email with role. |
| `PATCH` | `/members/workspaces/{workspace_id}/{user_id}` | Admin* | Update member role (*Owner required for owner role). |
| `DELETE` | `/members/workspaces/{workspace_id}/{user_id}` | Admin/Self | Remove member (blocks removing last owner). |
| `GET` | `/members/projects/{project_id}` | Member | List project members. |
| `POST` | `/members/projects/{project_id}` | Admin | Assign workspace member to project. |
| `DELETE` | `/members/projects/{project_id}/{user_id}` | Admin | Remove member from project. |

## Projects (`/projects`)

| Method | Endpoint | Min Role | Description |
| --- | --- | --- | --- |
| `GET` | `/projects?workspace_id=&status=` | Member | List workspace projects with task progress stats (cached). |
| `POST` | `/projects` | Admin | Create project with unique key. |
| `GET` | `/projects/{project_id}` | Member | Get project details (cached). |
| `PATCH` | `/projects/{project_id}` | Admin | Update project details/dates/status. |
| `POST` | `/projects/{project_id}/archive` | Admin | Archive project. |
| `DELETE` | `/projects/{project_id}` | Admin | Cascade delete project and nested tasks/comments/activity. |

## Tasks (`/tasks`)

| Method | Endpoint | Min Role | Description |
| --- | --- | --- | --- |
| `GET` | `/tasks` | Member | Search, filter (`workspace_id`, `project_id`, `search`, `status`, `priority`, `assignee_id`, `label`, `overdue`, `due_before`, `due_after`), sort (`created_at`, `updated_at`, `due_date`, `priority`, `position`), paginate (`page`, `page_size`). |
| `POST` | `/tasks` | Member | Create task with atomic sequential identifier (`KEY-N`). |
| `GET` | `/tasks/{task_id}` | Member | Fetch full task details. |
| `PATCH` | `/tasks/{task_id}` | Member | Update task fields and log granular activity entries. |
| `PATCH` | `/tasks/{task_id}/move` | Member | Persist Kanban drag-and-drop status & column position. |
| `DELETE` | `/tasks/{task_id}` | Reporter/Admin | Cascade delete task and comments. |
| `GET` | `/tasks/{task_id}/history` | Member | Paginated task activity log. |

## Comments (`/comments`)

| Method | Endpoint | Permission | Description |
| --- | --- | --- | --- |
| `GET` | `/comments/tasks/{task_id}` | Member | List task comments chronologically. |
| `POST` | `/comments/tasks/{task_id}` | Member | Post comment on task. |
| `PATCH` | `/comments/{comment_id}` | Author only | Edit own comment (`is_edited=true`). |
| `DELETE` | `/comments/{comment_id}` | Author only | Delete own comment. |

## Activities & Dashboard

| Method | Endpoint | Min Role | Description |
| --- | --- | --- | --- |
| `GET` | `/activities` | Member | Paginated activity log filtered by `workspace_id`, `project_id`, or `task_id`. |
| `GET` | `/dashboard/overview?workspace_id=` | Member | Aggregated KPIs, status/priority distributions, project progress, 14-day trend, upcoming deadlines, recent activity (Redis cached). |
