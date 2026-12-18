"""Dashboard analytics service computing real MongoDB statistics with Redis caching."""

from datetime import datetime, timedelta, timezone
from typing import Any

from pymongo.database import Database

from app.database.redis import RedisManager
from app.models.enums import (
    TASK_PRIORITY_ORDER,
    TASK_STATUS_ORDER,
    TaskPriority,
    TaskStatus,
)
from app.repositories.project_repo import ProjectRepository
from app.repositories.task_repo import ActivityRepository, TaskRepository
from app.repositories.user_repo import UserRepository
from app.services.serializers import activity_response, task_response
from app.services.workspace_service import WorkspaceService
from app.utils.helpers import ensure_utc, to_object_id

STATUS_LABELS = {
    TaskStatus.BACKLOG.value: "Backlog",
    TaskStatus.TODO.value: "Todo",
    TaskStatus.IN_PROGRESS.value: "In Progress",
    TaskStatus.IN_REVIEW.value: "In Review",
    TaskStatus.DONE.value: "Done",
}

PRIORITY_LABELS = {
    TaskPriority.LOW.value: "Low",
    TaskPriority.MEDIUM.value: "Medium",
    TaskPriority.HIGH.value: "High",
    TaskPriority.CRITICAL.value: "Critical",
}


class DashboardService:
    def __init__(self, db: Database[dict[str, Any]], redis_mgr: RedisManager) -> None:
        self.db = db
        self.redis = redis_mgr
        self.ws_service = WorkspaceService(db, redis_mgr)
        self.project_repo = ProjectRepository(db)
        self.task_repo = TaskRepository(db)
        self.activity_repo = ActivityRepository(db)
        self.user_repo = UserRepository(db)

    def get_overview(self, user: dict[str, Any], workspace_id: str) -> dict[str, Any]:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        self.ws_service.require_member(ws_oid, user["_id"])

        cache_key = f"dashboard:{workspace_id}:{user['_id']}"
        cached = self.redis.get_json(cache_key)
        if cached is not None:
            cached["cache_hit"] = True
            return cached

        now = datetime.now(timezone.utc)
        projects = self.project_repo.list_by_workspace(ws_oid)
        project_ids = [p["_id"] for p in projects]
        projects_map = {p["_id"]: p for p in projects}
        stats_map = self.project_repo.task_stats_map(project_ids)

        # Fetch status counts via aggregation
        status_counts = {s: 0 for s in TASK_STATUS_ORDER}
        for row in self.db.tasks.aggregate(
            [
                {"$match": {"workspace_id": ws_oid}},
                {"$group": {"_id": "$status", "count": {"$sum": 1}}},
            ]
        ):
            if row["_id"] in status_counts:
                status_counts[row["_id"]] = int(row["count"])

        # Priority counts via aggregation
        priority_counts = {p: 0 for p in TASK_PRIORITY_ORDER}
        for row in self.db.tasks.aggregate(
            [
                {"$match": {"workspace_id": ws_oid}},
                {"$group": {"_id": "$priority", "count": {"$sum": 1}}},
            ]
        ):
            if row["_id"] in priority_counts:
                priority_counts[row["_id"]] = int(row["count"])

        total_tasks = sum(status_counts.values())
        completed_tasks = status_counts[TaskStatus.DONE.value]
        in_progress_tasks = (
            status_counts[TaskStatus.IN_PROGRESS.value]
            + status_counts[TaskStatus.IN_REVIEW.value]
        )
        pending_tasks = (
            status_counts[TaskStatus.BACKLOG.value] + status_counts[TaskStatus.TODO.value]
        )
        overdue_tasks = int(
            self.db.tasks.count_documents(
                {
                    "workspace_id": ws_oid,
                    "status": {"$ne": TaskStatus.DONE.value},
                    "due_date": {"$lt": now},
                }
            )
        )
        assigned_to_me = int(
            self.db.tasks.count_documents(
                {
                    "workspace_id": ws_oid,
                    "assignee_id": user["_id"],
                    "status": {"$ne": TaskStatus.DONE.value},
                }
            )
        )

        # Project progress
        project_progress = []
        for p in projects:
            total, done = stats_map.get(p["_id"], (0, 0))
            pct = round((done / total) * 100, 1) if total else 0.0
            project_progress.append(
                {
                    "id": str(p["_id"]),
                    "name": p["name"],
                    "key": p["key"],
                    "status": p["status"],
                    "total_tasks": total,
                    "completed_tasks": done,
                    "progress_percent": pct,
                }
            )

        # 14-day created vs completed trend derived from task timestamps
        days_window = 14
        start_day = (now - timedelta(days=days_window - 1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        created_by_day: dict[str, int] = {}
        completed_by_day: dict[str, int] = {}
        for i in range(days_window):
            day_str = (start_day + timedelta(days=i)).strftime("%Y-%m-%d")
            created_by_day[day_str] = 0
            completed_by_day[day_str] = 0

        recent_tasks = list(
            self.db.tasks.find(
                {
                    "workspace_id": ws_oid,
                    "$or": [
                        {"created_at": {"$gte": start_day}},
                        {"completed_at": {"$gte": start_day}},
                    ],
                },
                {"created_at": 1, "completed_at": 1},
            )
        )
        for t in recent_tasks:
            c_dt = ensure_utc(t.get("created_at"))
            if c_dt and c_dt >= start_day:
                key = c_dt.strftime("%Y-%m-%d")
                if key in created_by_day:
                    created_by_day[key] += 1
            d_dt = ensure_utc(t.get("completed_at"))
            if d_dt and d_dt >= start_day:
                key = d_dt.strftime("%Y-%m-%d")
                if key in completed_by_day:
                    completed_by_day[key] += 1

        completion_trend = [
            {
                "date": day_str[5:],  # MM-DD
                "created": created_by_day[day_str],
                "completed": completed_by_day[day_str],
            }
            for day_str in sorted(created_by_day.keys())
        ]

        # Upcoming deadlines (next 14 days + overdue not yet done)
        upcoming_docs = list(
            self.db.tasks.find(
                {
                    "workspace_id": ws_oid,
                    "status": {"$ne": TaskStatus.DONE.value},
                    "due_date": {"$ne": None},
                }
            )
            .sort("due_date", 1)
            .limit(6)
        )
        user_ids = []
        for d in upcoming_docs:
            if d.get("assignee_id"):
                user_ids.append(d["assignee_id"])
            if d.get("reporter_id"):
                user_ids.append(d["reporter_id"])

        activity_docs, _ = self.activity_repo.list_paginated(
            {"workspace_id": ws_oid}, skip=0, limit=8
        )
        for a in activity_docs:
            if a.get("actor_id"):
                user_ids.append(a["actor_id"])

        users_map = self.user_repo.find_by_ids(user_ids)
        comment_counts = self.task_repo.comment_counts_map([d["_id"] for d in upcoming_docs])

        payload = {
            "workspace_id": str(ws_oid),
            "total_projects": len(projects),
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "pending_tasks": pending_tasks,
            "in_progress_tasks": in_progress_tasks,
            "overdue_tasks": overdue_tasks,
            "assigned_to_me": assigned_to_me,
            "status_distribution": [
                {"key": s, "name": STATUS_LABELS[s], "value": status_counts[s]}
                for s in TASK_STATUS_ORDER
            ],
            "priority_distribution": [
                {"key": p, "name": PRIORITY_LABELS[p], "value": priority_counts[p]}
                for p in TASK_PRIORITY_ORDER
            ],
            "project_progress": project_progress,
            "completion_trend": completion_trend,
            "upcoming_deadlines": [
                task_response(d, users_map, projects_map, comment_counts) for d in upcoming_docs
            ],
            "recent_activity": [activity_response(a, users_map) for a in activity_docs],
            "cache_hit": False,
        }

        self.redis.set_json(cache_key, payload, ttl_seconds=60)
        return payload
