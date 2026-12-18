"""Idempotent development demo data seed script for DevTrack.

Usage:
    ALLOW_DEMO_SEED=true python -m scripts.seed

Never run demo seeding in production!
"""

import logging
import os
import sys
from datetime import datetime, timedelta, timezone

from bson import ObjectId

# Ensure backend root is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.mongodb import mongo_manager
from app.models.enums import (
    ActivityAction,
    PRIORITY_RANK,
    ProjectStatus,
    TaskPriority,
    TaskStatus,
    WorkspaceRole,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger("seed")

DEMO_USERS = [
    {
        "full_name": "Alex Morgan",
        "email": "owner@devtrack.dev",
        "password": "Password123!",
        "job_title": "Engineering Director",
        "avatar_color": "#4F46E5",
        "role": WorkspaceRole.OWNER.value,
    },
    {
        "full_name": "Priya Nair",
        "email": "admin@devtrack.dev",
        "password": "Password123!",
        "job_title": "Product Manager",
        "avatar_color": "#0891B2",
        "role": WorkspaceRole.ADMIN.value,
    },
    {
        "full_name": "Jordan Lee",
        "email": "member@devtrack.dev",
        "password": "Password123!",
        "job_title": "Senior Frontend Engineer",
        "avatar_color": "#059669",
        "role": WorkspaceRole.MEMBER.value,
    },
    {
        "full_name": "Samira Patel",
        "email": "backend@devtrack.dev",
        "password": "Password123!",
        "job_title": "Backend Engineer",
        "avatar_color": "#D97706",
        "role": WorkspaceRole.MEMBER.value,
    },
]


def seed_database() -> None:
    settings = get_settings()
    if settings.is_production and not settings.allow_demo_seed:
        logger.error("Refusing to seed demo data in production environment.")
        sys.exit(1)

    db = mongo_manager.connect()
    now = datetime.now(timezone.utc)

    # 1. Seed users idempotently
    users_by_email: dict[str, dict] = {}
    for spec in DEMO_USERS:
        existing = db.users.find_one({"email": spec["email"]})
        if existing:
            users_by_email[spec["email"]] = existing
            continue
        doc = {
            "full_name": spec["full_name"],
            "email": spec["email"],
            "password_hash": hash_password(spec["password"]),
            "job_title": spec["job_title"],
            "avatar_color": spec["avatar_color"],
            "is_active": True,
            "created_at": now - timedelta(days=30),
            "updated_at": now - timedelta(days=30),
        }
        res = db.users.insert_one(doc)
        doc["_id"] = res.inserted_id
        users_by_email[spec["email"]] = doc
        logger.info("Created demo user: %s", spec["email"])

    owner = users_by_email["owner@devtrack.dev"]
    admin = users_by_email["admin@devtrack.dev"]
    frontend_dev = users_by_email["member@devtrack.dev"]
    backend_dev = users_by_email["backend@devtrack.dev"]

    # 2. Seed workspace idempotently
    ws_slug = "acme-product-engineering"
    workspace = db.workspaces.find_one({"slug": ws_slug})
    if not workspace:
        ws_doc = {
            "name": "Acme Product Engineering",
            "slug": ws_slug,
            "description": "Core platform, web dashboard, and mobile release workspace for Acme Engineering.",
            "owner_id": owner["_id"],
            "created_at": now - timedelta(days=25),
            "updated_at": now - timedelta(days=2),
        }
        res = db.workspaces.insert_one(ws_doc)
        ws_doc["_id"] = res.inserted_id
        workspace = ws_doc
        logger.info("Created demo workspace: %s", workspace["name"])

        db.activities.insert_one(
            {
                "workspace_id": workspace["_id"],
                "project_id": None,
                "task_id": None,
                "task_identifier": None,
                "actor_id": owner["_id"],
                "action": ActivityAction.WORKSPACE_CREATED.value,
                "message": f"Created workspace '{workspace['name']}'",
                "metadata": {},
                "created_at": now - timedelta(days=25),
            }
        )

    ws_id: ObjectId = workspace["_id"]

    # Workspace members
    for spec in DEMO_USERS:
        u = users_by_email[spec["email"]]
        db.workspace_members.update_one(
            {"workspace_id": ws_id, "user_id": u["_id"]},
            {
                "$setOnInsert": {
                    "workspace_id": ws_id,
                    "user_id": u["_id"],
                    "role": spec["role"],
                    "joined_at": now - timedelta(days=24),
                }
            },
            upsert=True,
        )

    # 3. Seed projects
    project_specs = [
        {
            "key": "CORE",
            "name": "Core API Platform",
            "description": "Authentication, rate limiting, MongoDB indexing, and Redis caching layer for v2 APIs.",
            "status": ProjectStatus.ACTIVE.value,
            "start_date": now - timedelta(days=20),
            "due_date": now + timedelta(days=25),
        },
        {
            "key": "WEB",
            "name": "DevTrack Web App",
            "description": "Modern React dashboard, Kanban board, analytics charts, and responsive design system.",
            "status": ProjectStatus.ACTIVE.value,
            "start_date": now - timedelta(days=18),
            "due_date": now + timedelta(days=18),
        },
        {
            "key": "OPS",
            "name": "Cloud & DevOps Rollout",
            "description": "Docker Compose orchestration, CI pipelines, backup policies, and observability metrics.",
            "status": ProjectStatus.PLANNING.value,
            "start_date": now - timedelta(days=7),
            "due_date": now + timedelta(days=40),
        },
    ]

    projects_by_key: dict[str, dict] = {}
    for pspec in project_specs:
        existing_proj = db.projects.find_one({"workspace_id": ws_id, "key": pspec["key"]})
        if existing_proj:
            projects_by_key[pspec["key"]] = existing_proj
            continue
        p_doc = {
            "workspace_id": ws_id,
            "name": pspec["name"],
            "key": pspec["key"],
            "description": pspec["description"],
            "status": pspec["status"],
            "start_date": pspec["start_date"],
            "due_date": pspec["due_date"],
            "owner_id": owner["_id"],
            "created_at": now - timedelta(days=18),
            "updated_at": now - timedelta(days=1),
        }
        res = db.projects.insert_one(p_doc)
        p_doc["_id"] = res.inserted_id
        projects_by_key[pspec["key"]] = p_doc
        logger.info("Created demo project: %s (%s)", pspec["name"], pspec["key"])

        for u in users_by_email.values():
            db.project_members.update_one(
                {"project_id": p_doc["_id"], "user_id": u["_id"]},
                {
                    "$setOnInsert": {
                        "project_id": p_doc["_id"],
                        "user_id": u["_id"],
                        "added_at": now - timedelta(days=17),
                    }
                },
                upsert=True,
            )

        db.activities.insert_one(
            {
                "workspace_id": ws_id,
                "project_id": p_doc["_id"],
                "task_id": None,
                "task_identifier": None,
                "actor_id": admin["_id"],
                "action": ActivityAction.PROJECT_CREATED.value,
                "message": f"Created project '{pspec['name']}' ({pspec['key']})",
                "metadata": {"project_key": pspec["key"]},
                "created_at": now - timedelta(days=18),
            }
        )

    # 4. Seed 18 realistic tasks across all statuses and priorities
    task_specs = [
        # CORE
        ("CORE", "Implement Argon2id password hashing", "Replace legacy hashing with Argon2id and transparent rehash checks.", backend_dev, owner, TaskPriority.CRITICAL, TaskStatus.DONE, ["security", "auth"], -12, -8, -10),
        ("CORE", "Add Redis sliding cache for dashboard stats", "Cache dashboard overview responses with explicit mutation invalidation.", backend_dev, admin, TaskPriority.HIGH, TaskStatus.DONE, ["redis", "performance"], -11, -6, -7),
        ("CORE", "Enforce CSRF double-submit on token refresh", "Validate X-CSRF-Token header against readable cookie during rotation.", backend_dev, owner, TaskPriority.CRITICAL, TaskStatus.IN_REVIEW, ["security", "auth"], -9, 2, None),
        ("CORE", "Add MongoDB compound indexes for task filters", "Create indexes covering workspace, status, priority, assignee, and due_date.", backend_dev, owner, TaskPriority.HIGH, TaskStatus.IN_PROGRESS, ["database", "indexing"], -8, 4, None),
        ("CORE", "Implement login rate limiting via Redis", "Block brute-force credential attempts with Retry-After headers.", backend_dev, admin, TaskPriority.HIGH, TaskStatus.TODO, ["security", "redis"], -5, 7, None),
        ("CORE", "Audit RBAC rules for project deletion", "Ensure members cannot escalate privileges or delete workspace projects.", owner, admin, TaskPriority.MEDIUM, TaskStatus.BACKLOG, ["rbac", "audit"], -4, 14, None),
        # WEB
        ("WEB", "Design responsive sidebar & top navigation shell", "Collapsible mobile drawer, workspace switcher, and quick search trigger.", frontend_dev, admin, TaskPriority.HIGH, TaskStatus.DONE, ["ui", "design-system"], -13, -7, -9),
        ("WEB", "Build interactive Kanban board with drag-and-drop", "Persist status and column ordering changes directly to MongoDB.", frontend_dev, admin, TaskPriority.CRITICAL, TaskStatus.DONE, ["kanban", "ux"], -10, -4, -5),
        ("WEB", "Add Recharts analytics widgets to dashboard", "Status donut, priority bar chart, project progress, and 14-day trend.", frontend_dev, owner, TaskPriority.HIGH, TaskStatus.IN_PROGRESS, ["analytics", "charts"], -7, 3, None),
        ("WEB", "Create task detail drawer with comment thread", "Inline editing for status, priority, labels, due date, and author-only comment edits.", frontend_dev, admin, TaskPriority.MEDIUM, TaskStatus.IN_REVIEW, ["tasks", "comments"], -6, -1, None),  # overdue
        ("WEB", "Polish empty states and loading skeletons", "Add consistent skeletons across tables, board columns, and dashboard cards.", frontend_dev, admin, TaskPriority.LOW, TaskStatus.TODO, ["ux", "polish"], -4, 9, None),
        ("WEB", "Build team management invitation flow", "Search registered users and invite them with Owner/Admin/Member roles.", admin, owner, TaskPriority.MEDIUM, TaskStatus.TODO, ["team", "rbac"], -3, 6, None),
        ("WEB", "Implement keyboard shortcuts for quick task modal", "Press C to open Create Task modal from anywhere inside workspace.", frontend_dev, owner, TaskPriority.LOW, TaskStatus.BACKLOG, ["accessibility", "ux"], -2, 16, None),
        ("WEB", "Fix mobile horizontal scroll on Kanban columns", "Improve snap scrolling on screens narrower than 768px.", frontend_dev, admin, TaskPriority.HIGH, TaskStatus.IN_PROGRESS, ["bug", "mobile"], -5, -2, None),  # overdue
        # OPS
        ("OPS", "Author multi-stage Dockerfiles for backend & frontend", "Keep runtime images small and run frontend behind Nginx SPA fallback.", owner, owner, TaskPriority.HIGH, TaskStatus.DONE, ["docker", "devops"], -9, -3, -3),
        ("OPS", "Configure Docker Compose health checks & volumes", "Ensure backend waits for healthy MongoDB and Redis containers.", owner, admin, TaskPriority.HIGH, TaskStatus.IN_REVIEW, ["docker", "compose"], -6, 2, None),
        ("OPS", "Document API contract and database schema", "Maintain docs/API_DOCUMENTATION.md and docs/DATABASE_SCHEMA.md.", admin, owner, TaskPriority.MEDIUM, TaskStatus.TODO, ["docs"], -3, 10, None),
        ("OPS", "Draft automated backup & restore runbook", "Scheduled mongodump retention policy for self-hosted deployments.", backend_dev, owner, TaskPriority.LOW, TaskStatus.BACKLOG, ["ops", "mongodb"], -1, 21, None),
    ]

    seq_counters: dict[str, int] = {}
    pos_counters: dict[tuple[str, str], int] = {}
    created_tasks: list[dict] = []

    for idx, (pkey, title, desc, assignee, reporter, prio, status, labels, c_off, due_off, done_off) in enumerate(task_specs):
        seq_counters[pkey] = seq_counters.get(pkey, 0) + 1
        identifier = f"{pkey}-{seq_counters[pkey]}"
        project = projects_by_key[pkey]

        existing_task = db.tasks.find_one({"identifier": identifier})
        if existing_task:
            created_tasks.append(existing_task)
            continue

        pos_key = (pkey, status.value)
        pos = pos_counters.get(pos_key, 0)
        pos_counters[pos_key] = pos + 1

        created_at = now + timedelta(days=c_off)
        due_date = now + timedelta(days=due_off)
        completed_at = (now + timedelta(days=done_off)) if done_off is not None else None

        t_doc = {
            "identifier": identifier,
            "workspace_id": ws_id,
            "project_id": project["_id"],
            "title": title,
            "description": desc,
            "assignee_id": assignee["_id"],
            "reporter_id": reporter["_id"],
            "priority": prio.value,
            "priority_rank": PRIORITY_RANK[prio.value],
            "status": status.value,
            "labels": labels,
            "due_date": due_date,
            "position": pos,
            "completed_at": completed_at,
            "created_at": created_at,
            "updated_at": completed_at or created_at + timedelta(hours=6),
        }
        res = db.tasks.insert_one(t_doc)
        t_doc["_id"] = res.inserted_id
        created_tasks.append(t_doc)

        db.activities.insert_one(
            {
                "workspace_id": ws_id,
                "project_id": project["_id"],
                "task_id": t_doc["_id"],
                "task_identifier": identifier,
                "actor_id": reporter["_id"],
                "action": ActivityAction.TASK_CREATED.value,
                "message": f"Created task {identifier}: {title}",
                "metadata": {"status": status.value, "priority": prio.value},
                "created_at": created_at,
            }
        )
        if completed_at:
            db.activities.insert_one(
                {
                    "workspace_id": ws_id,
                    "project_id": project["_id"],
                    "task_id": t_doc["_id"],
                    "task_identifier": identifier,
                    "actor_id": assignee["_id"],
                    "action": ActivityAction.TASK_STATUS_CHANGED.value,
                    "message": f"Moved {identifier} to done",
                    "metadata": {"from": "in_review", "to": "done"},
                    "created_at": completed_at,
                }
            )

    # Keep atomic counters synchronized with seeded counts
    for pkey, max_seq in seq_counters.items():
        proj_id = projects_by_key[pkey]["_id"]
        current = db.counters.find_one({"_id": f"task_seq:{proj_id}"})
        if not current or current.get("seq", 0) < max_seq:
            db.counters.update_one(
                {"_id": f"task_seq:{proj_id}"},
                {"$set": {"seq": max_seq}},
                upsert=True,
            )

    # 5. Seed sample comments on a few tasks
    comment_samples = [
        ("CORE-3", owner, "Double-submit header check is looking clean. Let's make sure SameSite=Lax is documented for local HTTP vs prod HTTPS."),
        ("CORE-3", backend_dev, "Updated auth router and added unit tests covering missing/mismatched CSRF tokens."),
        ("WEB-3", admin, "Love the clean palette on the completion trend chart. Can we display exact tooltips on hover?"),
        ("WEB-3", frontend_dev, "Yes! Recharts Tooltip is styled with crisp surface cards and exact counts."),
        ("WEB-4", frontend_dev, "Inline label editing and due-date clear toggle are now wired directly to PATCH /api/v1/tasks/{id}."),
        ("OPS-2", owner, "Both mongodb and redis healthchecks pass cleanly before uvicorn starts."),
    ]
    for ident, author, content in comment_samples:
        task = db.tasks.find_one({"identifier": ident})
        if not task:
            continue
        exists = db.comments.find_one({"task_id": task["_id"], "author_id": author["_id"], "content": content})
        if exists:
            continue
        c_time = now - timedelta(hours=18)
        db.comments.insert_one(
            {
                "task_id": task["_id"],
                "workspace_id": ws_id,
                "project_id": task["project_id"],
                "author_id": author["_id"],
                "content": content,
                "is_edited": False,
                "created_at": c_time,
                "updated_at": c_time,
            }
        )
        db.activities.insert_one(
            {
                "workspace_id": ws_id,
                "project_id": task["project_id"],
                "task_id": task["_id"],
                "task_identifier": ident,
                "actor_id": author["_id"],
                "action": ActivityAction.COMMENT_ADDED.value,
                "message": f"Commented on {ident}",
                "metadata": {},
                "created_at": c_time,
            }
        )

    logger.info("Seed completed successfully! Workspace: %s | Tasks: %d", workspace["name"], len(created_tasks))
    logger.info("Demo credentials (password: Password123!):")
    for spec in DEMO_USERS:
        logger.info("  - %s (%s)", spec["email"], spec["role"])


if __name__ == "__main__":
    seed_database()
