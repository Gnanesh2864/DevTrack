"""Helpers that serialize MongoDB documents into API response structures."""

from datetime import datetime, timezone
from typing import Any

from app.models.enums import TaskStatus
from app.utils.helpers import ensure_utc


def user_summary(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    if not doc:
        return None
    return {
        "id": str(doc["_id"]),
        "full_name": doc["full_name"],
        "email": doc["email"],
        "avatar_color": doc.get("avatar_color", "#4F46E5"),
        "job_title": doc.get("job_title"),
    }


def user_response(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "full_name": doc["full_name"],
        "email": doc["email"],
        "avatar_color": doc.get("avatar_color", "#4F46E5"),
        "job_title": doc.get("job_title"),
        "is_active": doc.get("is_active", True),
        "created_at": ensure_utc(doc["created_at"]),
        "updated_at": ensure_utc(doc["updated_at"]),
    }


def is_task_overdue(doc: dict[str, Any], now: datetime | None = None) -> bool:
    due = ensure_utc(doc.get("due_date"))
    if due is None:
        return False
    if doc.get("status") == TaskStatus.DONE.value:
        return False
    ref = now or datetime.now(timezone.utc)
    return due < ref


def task_response(
    doc: dict[str, Any],
    users_map: dict[Any, dict[str, Any]],
    projects_map: dict[Any, dict[str, Any]],
    comment_counts: dict[Any, int] | None = None,
) -> dict[str, Any]:
    project = projects_map.get(doc.get("project_id"))
    assignee_doc = users_map.get(doc.get("assignee_id")) if doc.get("assignee_id") else None
    reporter_doc = users_map.get(doc.get("reporter_id")) if doc.get("reporter_id") else None
    return {
        "id": str(doc["_id"]),
        "identifier": doc["identifier"],
        "workspace_id": str(doc["workspace_id"]),
        "project_id": str(doc["project_id"]),
        "project_name": project["name"] if project else None,
        "project_key": project["key"] if project else None,
        "title": doc["title"],
        "description": doc.get("description", ""),
        "assignee": user_summary(assignee_doc),
        "reporter": user_summary(reporter_doc),
        "priority": doc["priority"],
        "status": doc["status"],
        "labels": doc.get("labels", []),
        "due_date": ensure_utc(doc.get("due_date")),
        "is_overdue": is_task_overdue(doc),
        "position": int(doc.get("position", 0)),
        "comment_count": (comment_counts or {}).get(doc["_id"], 0),
        "completed_at": ensure_utc(doc.get("completed_at")),
        "created_at": ensure_utc(doc["created_at"]),
        "updated_at": ensure_utc(doc["updated_at"]),
    }


def activity_response(
    doc: dict[str, Any],
    users_map: dict[Any, dict[str, Any]],
) -> dict[str, Any]:
    actor_doc = users_map.get(doc.get("actor_id")) if doc.get("actor_id") else None
    return {
        "id": str(doc["_id"]),
        "workspace_id": str(doc["workspace_id"]),
        "project_id": str(doc["project_id"]) if doc.get("project_id") else None,
        "task_id": str(doc["task_id"]) if doc.get("task_id") else None,
        "task_identifier": doc.get("task_identifier"),
        "actor": user_summary(actor_doc),
        "action": doc["action"],
        "message": doc["message"],
        "metadata": doc.get("metadata", {}),
        "created_at": ensure_utc(doc["created_at"]),
    }


def invalidate_workspace_caches(redis_mgr: Any, workspace_id: str, project_id: str | None = None) -> None:
    """Invalidate Redis caches impacted by workspace/project/task mutations."""
    redis_mgr.delete(f"ws:summary:{workspace_id}")
    redis_mgr.delete_pattern(f"dashboard:{workspace_id}:*")
    redis_mgr.delete_pattern(f"projects:ws:{workspace_id}:*")
    if project_id:
        redis_mgr.delete(f"project:{project_id}")
