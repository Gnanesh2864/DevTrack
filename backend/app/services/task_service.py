"""Task CRUD, Kanban move, backend search/filter/pagination, comments, and activity tracking."""

import math
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo.database import Database

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.core.security import utc_now
from app.database.redis import RedisManager
from app.models.enums import (
    ActivityAction,
    PRIORITY_RANK,
    TASK_PRIORITY_ORDER,
    TASK_STATUS_ORDER,
    TaskStatus,
    WorkspaceRole,
)
from app.repositories.project_repo import ProjectRepository
from app.repositories.task_repo import ActivityRepository, CommentRepository, TaskRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import UserSummary
from app.schemas.domain import (
    CommentCreateRequest,
    CommentUpdateRequest,
    TaskCreateRequest,
    TaskMoveRequest,
    TaskUpdateRequest,
)
from app.services.serializers import (
    activity_response,
    invalidate_workspace_caches,
    task_response,
    user_summary,
)
from app.services.workspace_service import ROLE_LEVEL, WorkspaceService
from app.utils.helpers import ensure_utc, escape_regex, sanitize_text, to_object_id


class TaskService:
    def __init__(self, db: Database[dict[str, Any]], redis_mgr: RedisManager) -> None:
        self.db = db
        self.redis = redis_mgr
        self.task_repo = TaskRepository(db)
        self.comment_repo = CommentRepository(db)
        self.activity_repo = ActivityRepository(db)
        self.project_repo = ProjectRepository(db)
        self.user_repo = UserRepository(db)
        self.ws_service = WorkspaceService(db, redis_mgr)

    def _log(
        self,
        workspace_id: ObjectId,
        project_id: ObjectId,
        task_id: ObjectId | None,
        task_identifier: str | None,
        actor_id: ObjectId,
        action: ActivityAction,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.activity_repo.create(
            {
                "workspace_id": workspace_id,
                "project_id": project_id,
                "task_id": task_id,
                "task_identifier": task_identifier,
                "actor_id": actor_id,
                "action": action.value,
                "message": message,
                "metadata": metadata or {},
                "created_at": utc_now(),
            }
        )

    def _hydrate_tasks(self, docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not docs:
            return []
        user_ids: list[ObjectId] = []
        project_ids: list[ObjectId] = []
        task_ids: list[ObjectId] = []
        for d in docs:
            if d.get("assignee_id"):
                user_ids.append(d["assignee_id"])
            if d.get("reporter_id"):
                user_ids.append(d["reporter_id"])
            project_ids.append(d["project_id"])
            task_ids.append(d["_id"])

        users_map = self.user_repo.find_by_ids(user_ids)
        projects_map = self.project_repo.find_by_ids(project_ids)
        comment_counts = self.task_repo.comment_counts_map(task_ids)
        return [task_response(d, users_map, projects_map, comment_counts) for d in docs]

    def list_tasks(
        self,
        user: dict[str, Any],
        workspace_id: str | None = None,
        project_id: str | None = None,
        search: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        assignee_id: str | None = None,
        label: str | None = None,
        overdue: bool | None = None,
        due_before: datetime | None = None,
        due_after: datetime | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {}

        if project_id:
            p_oid = to_object_id(project_id, "project_id")
            project = self.project_repo.find_by_id(p_oid)
            if not project:
                raise NotFoundError("Project not found")
            self.ws_service.require_member(project["workspace_id"], user["_id"])
            query["project_id"] = p_oid
            query["workspace_id"] = project["workspace_id"]
        elif workspace_id:
            ws_oid = to_object_id(workspace_id, "workspace_id")
            self.ws_service.require_member(ws_oid, user["_id"])
            query["workspace_id"] = ws_oid
        else:
            memberships = self.ws_service.repo.list_user_memberships(user["_id"])
            ws_ids = [m["workspace_id"] for m in memberships]
            if not ws_ids:
                return {"items": [], "total": 0, "page": page, "page_size": page_size, "total_pages": 0}
            query["workspace_id"] = {"$in": ws_ids}

        if status:
            statuses = [s.strip() for s in status.split(",") if s.strip()]
            invalid_statuses = [s for s in statuses if s not in TASK_STATUS_ORDER]
            if invalid_statuses:
                raise ValidationError(f"Invalid status filter: {', '.join(invalid_statuses)}")
            query["status"] = {"$in": statuses} if len(statuses) > 1 else statuses[0]

        if priority:
            priorities = [p.strip() for p in priority.split(",") if p.strip()]
            invalid_priorities = [p for p in priorities if p not in TASK_PRIORITY_ORDER]
            if invalid_priorities:
                raise ValidationError(f"Invalid priority filter: {', '.join(invalid_priorities)}")
            query["priority"] = {"$in": priorities} if len(priorities) > 1 else priorities[0]

        if assignee_id:
            if assignee_id == "me":
                query["assignee_id"] = user["_id"]
            elif assignee_id == "unassigned":
                query["assignee_id"] = None
            else:
                query["assignee_id"] = to_object_id(assignee_id, "assignee_id")

        if label:
            query["labels"] = label.strip().lower()

        if overdue is True:
            if "status" not in query:
                query["status"] = {"$ne": TaskStatus.DONE.value}
            elif query["status"] == TaskStatus.DONE.value:
                return {"items": [], "total": 0, "page": page, "page_size": page_size, "total_pages": 0}
            elif isinstance(query["status"], dict) and "$in" in query["status"]:
                remaining = [s for s in query["status"]["$in"] if s != TaskStatus.DONE.value]
                if not remaining:
                    return {"items": [], "total": 0, "page": page, "page_size": page_size, "total_pages": 0}
                query["status"] = {"$in": remaining} if len(remaining) > 1 else remaining[0]
            query["due_date"] = {"$lt": datetime.now(timezone.utc)}

        if due_before or due_after:
            due_filter: dict[str, Any] = query.get("due_date", {})
            if isinstance(due_filter, dict):
                if due_before:
                    due_filter["$lte"] = ensure_utc(due_before)
                if due_after:
                    due_filter["$gte"] = ensure_utc(due_after)
                query["due_date"] = due_filter

        if search and search.strip():
            safe = escape_regex(search)
            query["$or"] = [
                {"title": {"$regex": safe, "$options": "i"}},
                {"description": {"$regex": safe, "$options": "i"}},
                {"identifier": {"$regex": safe, "$options": "i"}},
            ]

        direction = 1 if sort_dir.lower() == "asc" else -1
        sort_map = {
            "created_at": [("created_at", direction)],
            "updated_at": [("updated_at", direction)],
            "due_date": [("due_date", direction), ("created_at", -1)],
            "priority": [("priority_rank", direction), ("created_at", -1)],
            "position": [("position", 1), ("created_at", 1)],
        }
        sort_spec = sort_map.get(sort_by, [("created_at", -1)])

        page = max(1, page)
        page_size = max(1, min(page_size, 200))
        skip = (page - 1) * page_size

        docs, total = self.task_repo.list_paginated(query, sort_spec, skip, page_size)
        items = self._hydrate_tasks(docs)
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": math.ceil(total / page_size) if total else 0,
        }

    def create(self, user: dict[str, Any], data: TaskCreateRequest) -> dict[str, Any]:
        p_oid = to_object_id(data.project_id, "project_id")
        project = self.project_repo.find_by_id(p_oid)
        if not project:
            raise NotFoundError("Project not found")
        self.ws_service.require_member(project["workspace_id"], user["_id"])

        assignee_oid: ObjectId | None = None
        assignee_user: dict[str, Any] | None = None
        if data.assignee_id:
            assignee_oid = to_object_id(data.assignee_id, "assignee_id")
            if not self.ws_service.repo.get_membership(project["workspace_id"], assignee_oid):
                raise ValidationError("Assignee must be a member of the workspace")
            assignee_user = self.user_repo.find_by_id(assignee_oid)

        seq = self.task_repo.next_task_number(p_oid)
        identifier = f"{project['key']}-{seq}"
        now = utc_now()
        position = self.task_repo.max_position(p_oid, data.status.value)

        doc = self.task_repo.create(
            {
                "identifier": identifier,
                "workspace_id": project["workspace_id"],
                "project_id": p_oid,
                "title": sanitize_text(data.title),
                "description": sanitize_text(data.description),
                "assignee_id": assignee_oid,
                "reporter_id": user["_id"],
                "priority": data.priority.value,
                "priority_rank": PRIORITY_RANK[data.priority.value],
                "status": data.status.value,
                "labels": data.labels,
                "due_date": ensure_utc(data.due_date),
                "position": position,
                "completed_at": now if data.status == TaskStatus.DONE else None,
                "created_at": now,
                "updated_at": now,
            }
        )

        self._log(
            project["workspace_id"],
            p_oid,
            doc["_id"],
            identifier,
            user["_id"],
            ActivityAction.TASK_CREATED,
            f"Created task {identifier}: {doc['title']}",
            {"status": doc["status"], "priority": doc["priority"]},
        )
        if assignee_user:
            self._log(
                project["workspace_id"],
                p_oid,
                doc["_id"],
                identifier,
                user["_id"],
                ActivityAction.TASK_ASSIGNED,
                f"Assigned {identifier} to {assignee_user['full_name']}",
                {"assignee_id": str(assignee_oid)},
            )

        invalidate_workspace_caches(self.redis, str(project["workspace_id"]), str(p_oid))
        return self._hydrate_tasks([doc])[0]

    def get(self, user: dict[str, Any], task_id: str) -> dict[str, Any]:
        t_oid = to_object_id(task_id, "task_id")
        doc = self.task_repo.find_by_id(t_oid)
        if not doc:
            raise NotFoundError("Task not found")
        self.ws_service.require_member(doc["workspace_id"], user["_id"])
        return self._hydrate_tasks([doc])[0]

    def update(self, user: dict[str, Any], task_id: str, data: TaskUpdateRequest) -> dict[str, Any]:
        t_oid = to_object_id(task_id, "task_id")
        doc = self.task_repo.find_by_id(t_oid)
        if not doc:
            raise NotFoundError("Task not found")
        self.ws_service.require_member(doc["workspace_id"], user["_id"])

        updates: dict[str, Any] = {}
        logs: list[tuple[ActivityAction, str, dict[str, Any]]] = []

        if data.title is not None:
            updates["title"] = sanitize_text(data.title)
        if data.description is not None:
            updates["description"] = sanitize_text(data.description)
        if data.labels is not None:
            updates["labels"] = data.labels

        if data.clear_due_date:
            updates["due_date"] = None
        elif data.due_date is not None:
            updates["due_date"] = ensure_utc(data.due_date)

        if data.clear_assignee:
            if doc.get("assignee_id") is not None:
                updates["assignee_id"] = None
                logs.append((ActivityAction.TASK_ASSIGNED, f"Unassigned {doc['identifier']}", {}))
        elif data.assignee_id is not None:
            assignee_oid = to_object_id(data.assignee_id, "assignee_id")
            if not self.ws_service.repo.get_membership(doc["workspace_id"], assignee_oid):
                raise ValidationError("Assignee must be a member of the workspace")
            if doc.get("assignee_id") != assignee_oid:
                assignee_user = self.user_repo.find_by_id(assignee_oid)
                updates["assignee_id"] = assignee_oid
                logs.append(
                    (
                        ActivityAction.TASK_ASSIGNED,
                        f"Assigned {doc['identifier']} to {assignee_user['full_name'] if assignee_user else 'member'}",
                        {"assignee_id": str(assignee_oid)},
                    )
                )

        if data.priority is not None and data.priority.value != doc["priority"]:
            updates["priority"] = data.priority.value
            updates["priority_rank"] = PRIORITY_RANK[data.priority.value]
            logs.append(
                (
                    ActivityAction.TASK_PRIORITY_CHANGED,
                    f"Changed priority of {doc['identifier']} from {doc['priority']} to {data.priority.value}",
                    {"from": doc["priority"], "to": data.priority.value},
                )
            )

        now = utc_now()
        if data.status is not None and data.status.value != doc["status"]:
            old_status = doc["status"]
            new_status = data.status.value
            updates["status"] = new_status
            updates["position"] = self.task_repo.max_position(doc["project_id"], new_status)
            if new_status == TaskStatus.DONE.value:
                updates["completed_at"] = now
            elif old_status == TaskStatus.DONE.value:
                updates["completed_at"] = None
            logs.append(
                (
                    ActivityAction.TASK_STATUS_CHANGED,
                    f"Moved {doc['identifier']} from {old_status} to {new_status}",
                    {"from": old_status, "to": new_status},
                )
            )

        if not updates:
            return self._hydrate_tasks([doc])[0]

        updates["updated_at"] = now
        updated = self.task_repo.update(t_oid, updates) or doc

        if not logs:
            logs.append(
                (
                    ActivityAction.TASK_UPDATED,
                    f"Updated task {doc['identifier']}",
                    {"fields": sorted(updates.keys())},
                )
            )

        for action, msg, meta in logs:
            self._log(
                doc["workspace_id"],
                doc["project_id"],
                t_oid,
                doc["identifier"],
                user["_id"],
                action,
                msg,
                meta,
            )

        invalidate_workspace_caches(self.redis, str(doc["workspace_id"]), str(doc["project_id"]))
        return self._hydrate_tasks([updated])[0]

    def move(self, user: dict[str, Any], task_id: str, data: TaskMoveRequest) -> dict[str, Any]:
        t_oid = to_object_id(task_id, "task_id")
        doc = self.task_repo.find_by_id(t_oid)
        if not doc:
            raise NotFoundError("Task not found")
        self.ws_service.require_member(doc["workspace_id"], user["_id"])

        old_status = doc["status"]
        new_status = data.status.value
        now = utc_now()

        # Reindex destination siblings cleanly around target position
        clamped_pos = self.task_repo.shift_positions_for_move(
            doc["project_id"], new_status, data.position, t_oid
        )

        updates: dict[str, Any] = {
            "status": new_status,
            "position": clamped_pos,
            "updated_at": now,
        }
        if new_status == TaskStatus.DONE.value and old_status != TaskStatus.DONE.value:
            updates["completed_at"] = now
        elif new_status != TaskStatus.DONE.value and old_status == TaskStatus.DONE.value:
            updates["completed_at"] = None

        updated = self.task_repo.update(t_oid, updates) or doc

        if old_status != new_status:
            self._log(
                doc["workspace_id"],
                doc["project_id"],
                t_oid,
                doc["identifier"],
                user["_id"],
                ActivityAction.TASK_STATUS_CHANGED,
                f"Moved {doc['identifier']} from {old_status} to {new_status}",
                {"from": old_status, "to": new_status},
            )
        invalidate_workspace_caches(self.redis, str(doc["workspace_id"]), str(doc["project_id"]))
        return self._hydrate_tasks([updated])[0]

    def delete(self, user: dict[str, Any], task_id: str) -> None:
        t_oid = to_object_id(task_id, "task_id")
        doc = self.task_repo.find_by_id(t_oid)
        if not doc:
            raise NotFoundError("Task not found")
        _, membership = self.ws_service.require_member(doc["workspace_id"], user["_id"])

        is_reporter = doc.get("reporter_id") == user["_id"]
        is_admin = ROLE_LEVEL[membership["role"]] >= ROLE_LEVEL[WorkspaceRole.ADMIN.value]
        if not is_reporter and not is_admin:
            raise ForbiddenError("Only the task reporter or workspace admins can delete this task")

        ws_id = doc["workspace_id"]
        proj_id = doc["project_id"]
        identifier = doc["identifier"]
        self.task_repo.delete_cascade(t_oid)
        self._log(
            ws_id,
            proj_id,
            None,
            identifier,
            user["_id"],
            ActivityAction.TASK_DELETED,
            f"Deleted task {identifier}",
        )
        invalidate_workspace_caches(self.redis, str(ws_id), str(proj_id))

    # Comments
    def list_comments(self, user: dict[str, Any], task_id: str) -> list[dict[str, Any]]:
        t_oid = to_object_id(task_id, "task_id")
        task = self.task_repo.find_by_id(t_oid)
        if not task:
            raise NotFoundError("Task not found")
        self.ws_service.require_member(task["workspace_id"], user["_id"])

        docs = self.comment_repo.list_by_task(t_oid)
        users_map = self.user_repo.find_by_ids([d["author_id"] for d in docs])
        return [
            {
                "id": str(d["_id"]),
                "task_id": str(d["task_id"]),
                "author": UserSummary(**user_summary(users_map[d["author_id"]])).model_dump(),
                "content": d["content"],
                "is_edited": bool(d.get("is_edited", False)),
                "created_at": ensure_utc(d["created_at"]),
                "updated_at": ensure_utc(d["updated_at"]),
            }
            for d in docs
            if d["author_id"] in users_map
        ]

    def add_comment(self, user: dict[str, Any], task_id: str, data: CommentCreateRequest) -> dict[str, Any]:
        t_oid = to_object_id(task_id, "task_id")
        task = self.task_repo.find_by_id(t_oid)
        if not task:
            raise NotFoundError("Task not found")
        self.ws_service.require_member(task["workspace_id"], user["_id"])

        content = sanitize_text(data.content)
        if not content:
            raise ValidationError("Comment cannot be empty")
        now = utc_now()
        doc = self.comment_repo.create(
            {
                "task_id": t_oid,
                "workspace_id": task["workspace_id"],
                "project_id": task["project_id"],
                "author_id": user["_id"],
                "content": content,
                "is_edited": False,
                "created_at": now,
                "updated_at": now,
            }
        )
        self._log(
            task["workspace_id"],
            task["project_id"],
            t_oid,
            task["identifier"],
            user["_id"],
            ActivityAction.COMMENT_ADDED,
            f"Commented on {task['identifier']}",
        )
        invalidate_workspace_caches(self.redis, str(task["workspace_id"]), str(task["project_id"]))
        return {
            "id": str(doc["_id"]),
            "task_id": str(t_oid),
            "author": UserSummary(**user_summary(user)).model_dump(),
            "content": doc["content"],
            "is_edited": False,
            "created_at": ensure_utc(now),
            "updated_at": ensure_utc(now),
        }

    def update_comment(
        self,
        user: dict[str, Any],
        comment_id: str,
        data: CommentUpdateRequest,
    ) -> dict[str, Any]:
        c_oid = to_object_id(comment_id, "comment_id")
        comment = self.comment_repo.find_by_id(c_oid)
        if not comment:
            raise NotFoundError("Comment not found")
        self.ws_service.require_member(comment["workspace_id"], user["_id"])

        if comment["author_id"] != user["_id"]:
            raise ForbiddenError("You can only edit your own comments")

        content = sanitize_text(data.content)
        if not content:
            raise ValidationError("Comment cannot be empty")
        now = utc_now()
        updated = self.comment_repo.update(
            c_oid, {"content": content, "is_edited": True, "updated_at": now}
        ) or comment
        return {
            "id": str(updated["_id"]),
            "task_id": str(updated["task_id"]),
            "author": UserSummary(**user_summary(user)).model_dump(),
            "content": updated["content"],
            "is_edited": True,
            "created_at": ensure_utc(updated["created_at"]),
            "updated_at": ensure_utc(updated["updated_at"]),
        }

    def delete_comment(self, user: dict[str, Any], comment_id: str) -> None:
        c_oid = to_object_id(comment_id, "comment_id")
        comment = self.comment_repo.find_by_id(c_oid)
        if not comment:
            raise NotFoundError("Comment not found")
        self.ws_service.require_member(comment["workspace_id"], user["_id"])

        if comment["author_id"] != user["_id"]:
            raise ForbiddenError("You can only delete your own comments")

        self.comment_repo.delete(c_oid)
        task = self.task_repo.find_by_id(comment["task_id"])
        self._log(
            comment["workspace_id"],
            comment["project_id"],
            comment["task_id"],
            task["identifier"] if task else None,
            user["_id"],
            ActivityAction.COMMENT_DELETED,
            f"Deleted a comment on {task['identifier'] if task else 'task'}",
        )
        invalidate_workspace_caches(
            self.redis, str(comment["workspace_id"]), str(comment["project_id"])
        )

    # Activities
    def list_activities(
        self,
        user: dict[str, Any],
        workspace_id: str | None = None,
        project_id: str | None = None,
        task_id: str | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {}
        if task_id:
            t_oid = to_object_id(task_id, "task_id")
            task = self.task_repo.find_by_id(t_oid)
            if not task:
                raise NotFoundError("Task not found")
            self.ws_service.require_member(task["workspace_id"], user["_id"])
            query["task_id"] = t_oid
        elif project_id:
            p_oid = to_object_id(project_id, "project_id")
            project = self.project_repo.find_by_id(p_oid)
            if not project:
                raise NotFoundError("Project not found")
            self.ws_service.require_member(project["workspace_id"], user["_id"])
            query["project_id"] = p_oid
        elif workspace_id:
            ws_oid = to_object_id(workspace_id, "workspace_id")
            self.ws_service.require_member(ws_oid, user["_id"])
            query["workspace_id"] = ws_oid
        else:
            memberships = self.ws_service.repo.list_user_memberships(user["_id"])
            ws_ids = [m["workspace_id"] for m in memberships]
            if not ws_ids:
                return {"items": [], "total": 0, "page": page, "page_size": page_size, "total_pages": 0}
            query["workspace_id"] = {"$in": ws_ids}

        page = max(1, page)
        page_size = max(1, min(page_size, 100))
        skip = (page - 1) * page_size
        docs, total = self.activity_repo.list_paginated(query, skip, page_size)
        users_map = self.user_repo.find_by_ids([d["actor_id"] for d in docs if d.get("actor_id")])
        return {
            "items": [activity_response(d, users_map) for d in docs],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": math.ceil(total / page_size) if total else 0,
        }
