# Database Schema (MongoDB)

DevTrack uses MongoDB with explicit BSON `ObjectId` references, UTC-aware timestamps, and targeted compound indexes for filtering and sorting.

## Collections & Indexes

### `users`
- Fields: `_id`, `full_name`, `email`, `password_hash` (Argon2id), `job_title`, `avatar_color`, `is_active`, `created_at`, `updated_at`
- Indexes:
  - `idx_users_email_unique`: `{ email: 1 }` (**unique**)

### `workspaces`
- Fields: `_id`, `name`, `slug`, `description`, `owner_id` (ObjectId → `users`), `created_at`, `updated_at`
- Indexes:
  - `idx_workspaces_slug_unique`: `{ slug: 1 }` (**unique**)
  - `idx_workspaces_owner`: `{ owner_id: 1 }`

### `workspace_members`
- Fields: `_id`, `workspace_id` (ObjectId → `workspaces`), `user_id` (ObjectId → `users`), `role` (`owner` | `admin` | `member`), `joined_at`
- Indexes:
  - `idx_ws_members_unique`: `{ workspace_id: 1, user_id: 1 }` (**unique**)
  - `idx_ws_members_user`: `{ user_id: 1 }`

### `projects`
- Fields: `_id`, `workspace_id`, `name`, `key`, `description`, `status` (`planning` | `active` | `on_hold` | `completed` | `archived`), `start_date`, `due_date`, `owner_id`, `created_at`, `updated_at`
- Indexes:
  - `idx_projects_ws_key_unique`: `{ workspace_id: 1, key: 1 }` (**unique**)
  - `idx_projects_ws_status`: `{ workspace_id: 1, status: 1 }`

### `project_members`
- Fields: `_id`, `project_id`, `user_id`, `added_at`
- Indexes:
  - `idx_proj_members_unique`: `{ project_id: 1, user_id: 1 }` (**unique**)
  - `idx_proj_members_user`: `{ user_id: 1 }`

### `tasks`
- Fields: `_id`, `identifier` (e.g. `CORE-3`), `workspace_id`, `project_id`, `title`, `description`, `assignee_id`, `reporter_id`, `priority`, `priority_rank` (1–4 for index sorting), `status`, `labels` (string[]), `due_date`, `position` (int), `completed_at`, `created_at`, `updated_at`
- Indexes:
  - `idx_tasks_ws_identifier_unique`: `{ workspace_id: 1, identifier: 1 }` (**unique** — scopes keys per tenant/workspace)
  - `idx_tasks_board`: `{ project_id: 1, status: 1, position: 1 }`
  - `idx_tasks_ws_status`: `{ workspace_id: 1, status: 1 }`
  - `idx_tasks_ws_assignee`: `{ workspace_id: 1, assignee_id: 1 }`
  - `idx_tasks_ws_priority`: `{ workspace_id: 1, priority: 1 }`
  - `idx_tasks_ws_due_date`: `{ workspace_id: 1, due_date: 1 }`
  - `idx_tasks_ws_labels`: `{ workspace_id: 1, labels: 1 }`
  - `idx_tasks_ws_created`: `{ workspace_id: 1, created_at: -1 }`
  - `idx_tasks_text_search`: text index on `{ title, description, identifier }`

### `comments`
- Fields: `_id`, `task_id`, `workspace_id`, `project_id`, `author_id`, `content`, `is_edited`, `created_at`, `updated_at`
- Indexes:
  - `idx_comments_task_created`: `{ task_id: 1, created_at: 1 }`

### `activities`
- Fields: `_id`, `workspace_id`, `project_id`, `task_id`, `task_identifier`, `actor_id`, `action`, `message`, `metadata`, `created_at`
- Indexes:
  - `idx_activities_ws_created`: `{ workspace_id: 1, created_at: -1 }`
  - `idx_activities_proj_created`: `{ project_id: 1, created_at: -1 }`
  - `idx_activities_task_created`: `{ task_id: 1, created_at: -1 }`

### `refresh_tokens`
- Fields: `_id`, `user_id`, `token_hash` (SHA-256), `revoked` (bool), `created_at`, `expires_at`
- Indexes:
  - `idx_refresh_token_hash_unique`: `{ token_hash: 1 }` (**unique**)
  - `idx_refresh_user`: `{ user_id: 1 }`
  - `idx_refresh_expires_ttl`: `{ expires_at: 1 }` (**TTL `expireAfterSeconds=0`**)

### `counters`
- Fields: `_id` (`task_seq:{project_id}`), `seq` (int)
- Used via `find_one_and_update(..., {"$inc": {"seq": 1}}, upsert=True)` to generate sequential task identifiers atomically.

## Consistency & Cascading Deletes

- Deleting a **workspace** deletes its `comments`, `tasks`, `project_members`, `projects`, `activities`, and `workspace_members`.
- Deleting a **project** deletes its `comments`, `tasks`, `activities`, and `project_members`.
- Deleting a **task** deletes its `comments` and `activities`, then logs a `task_deleted` event.
- Removing a **workspace member** also removes their `project_members` entries inside that workspace.
