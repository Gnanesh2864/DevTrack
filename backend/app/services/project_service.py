"""Project CRUD, archiving, caching, and project membership service."""

from typing import Any

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.security import utc_now
from app.database.redis import RedisManager
from app.models.enums import ActivityAction, ProjectStatus, WorkspaceRole
from app.repositories.project_repo import ProjectRepository
from app.repositories.task_repo import ActivityRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import UserSummary
from app.schemas.domain import ProjectCreateRequest, ProjectUpdateRequest
from app.services.serializers import invalidate_workspace_caches, user_summary
from app.services.workspace_service import WorkspaceService
from app.utils.helpers import ensure_utc, make_project_key, sanitize_text, to_object_id


class ProjectService:
    def __init__(self, db: Database[dict[str, Any]], redis_mgr: RedisManager) -> None:
        self.db = db
        self.redis = redis_mgr
        self.repo = ProjectRepository(db)
        self.user_repo = UserRepository(db)
        self.ws_service = WorkspaceService(db, redis_mgr)
        self.activity_repo = ActivityRepository(db)

    def _log(
        self,
        workspace_id: ObjectId,
        project_id: ObjectId,
        actor_id: ObjectId,
        action: ActivityAction,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.activity_repo.create(
            {
                "workspace_id": workspace_id,
                "project_id": project_id,
                "task_id": None,
                "task_identifier": None,
                "actor_id": actor_id,
                "action": action.value,
                "message": message,
                "metadata": metadata or {},
                "created_at": utc_now(),
            }
        )

    def _serialize(
        self,
        doc: dict[str, Any],
        stats: tuple[int, int] = (0, 0),
        member_count: int | None = None,
    ) -> dict[str, Any]:
        total, completed = stats
        progress = round((completed / total) * 100, 1) if total else 0.0
        return {
            "id": str(doc["_id"]),
            "workspace_id": str(doc["workspace_id"]),
            "name": doc["name"],
            "key": doc["key"],
            "description": doc.get("description", ""),
            "status": doc["status"],
            "start_date": ensure_utc(doc.get("start_date")),
            "due_date": ensure_utc(doc.get("due_date")),
            "owner_id": str(doc["owner_id"]),
            "task_count": total,
            "completed_task_count": completed,
            "progress_percent": progress,
            "member_count": (
                member_count if member_count is not None else self.repo.count_members(doc["_id"])
            ),
            "created_at": ensure_utc(doc["created_at"]),
            "updated_at": ensure_utc(doc["updated_at"]),
        }

    def _unique_key(self, workspace_id: ObjectId, name: str, requested_key: str | None) -> str:
        if requested_key:
            key = requested_key.upper()
            if self.repo.find_by_key(workspace_id, key):
                raise ConflictError(f"Project key '{key}' is already used in this workspace")
            return key
        base = make_project_key(name)
        candidate = base
        idx = 2
        while self.repo.find_by_key(workspace_id, candidate):
            candidate = f"{base[:4]}{idx}"
            idx += 1
        return candidate

    def list_projects(
        self,
        user: dict[str, Any],
        workspace_id: str,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        self.ws_service.require_member(ws_oid, user["_id"])

        cache_key = f"projects:ws:{workspace_id}:{status or 'all'}"
        cached = self.redis.get_json(cache_key)
        if cached is not None:
            return cached

        docs = self.repo.list_by_workspace(ws_oid, status=status)
        stats_map = self.repo.task_stats_map([d["_id"] for d in docs])
        serialized = [self._serialize(d, stats_map.get(d["_id"], (0, 0))) for d in docs]
        self.redis.set_json(cache_key, serialized, ttl_seconds=60)
        return serialized

    def create(self, user: dict[str, Any], data: ProjectCreateRequest) -> dict[str, Any]:
        ws_oid = to_object_id(data.workspace_id, "workspace_id")
        self.ws_service.require_member(ws_oid, user["_id"], WorkspaceRole.ADMIN)

        if data.start_date and data.due_date and data.due_date < data.start_date:
            raise ValidationError("Project due date cannot be earlier than start date")

        name = sanitize_text(data.name)
        key = self._unique_key(ws_oid, name, data.key)
        now = utc_now()
        try:
            doc = self.repo.create(
                {
                    "workspace_id": ws_oid,
                    "name": name,
                    "key": key,
                    "description": sanitize_text(data.description),
                    "status": data.status.value,
                    "start_date": ensure_utc(data.start_date),
                    "due_date": ensure_utc(data.due_date),
                    "owner_id": user["_id"],
                    "created_at": now,
                    "updated_at": now,
                }
            )
        except DuplicateKeyError as exc:
            raise ConflictError(f"Project key '{key}' already exists") from exc

        self.repo.add_member(
            {"project_id": doc["_id"], "user_id": user["_id"], "added_at": now}
        )
        self._log(
            ws_oid,
            doc["_id"],
            user["_id"],
            ActivityAction.PROJECT_CREATED,
            f"Created project '{name}' ({key})",
            {"project_key": key},
        )
        invalidate_workspace_caches(self.redis, str(ws_oid), str(doc["_id"]))
        return self._serialize(doc, (0, 0), member_count=1)

    def get(self, user: dict[str, Any], project_id: str) -> dict[str, Any]:
        p_oid = to_object_id(project_id, "project_id")
        project = self.repo.find_by_id(p_oid)
        if not project:
            raise NotFoundError("Project not found")
        self.ws_service.require_member(project["workspace_id"], user["_id"])

        cache_key = f"projects:ws:{project['workspace_id']}:detail:{project_id}"
        cached = self.redis.get_json(cache_key)
        if cached is not None:
            return cached

        stats = self.repo.task_stats_map([p_oid]).get(p_oid, (0, 0))
        payload = self._serialize(project, stats)
        self.redis.set_json(cache_key, payload, ttl_seconds=60)
        return payload

    def update(self, user: dict[str, Any], project_id: str, data: ProjectUpdateRequest) -> dict[str, Any]:
        p_oid = to_object_id(project_id, "project_id")
        project = self.repo.find_by_id(p_oid)
        if not project:
            raise NotFoundError("Project not found")
        self.ws_service.require_member(project["workspace_id"], user["_id"], WorkspaceRole.ADMIN)

        updates: dict[str, Any] = {}
        if data.name is not None:
            updates["name"] = sanitize_text(data.name)
        if data.description is not None:
            updates["description"] = sanitize_text(data.description)
        if data.status is not None:
            updates["status"] = data.status.value
        if data.start_date is not None:
            updates["start_date"] = ensure_utc(data.start_date)
        if data.due_date is not None:
            updates["due_date"] = ensure_utc(data.due_date)

        eff_start = ensure_utc(updates.get("start_date", project.get("start_date")))
        eff_due = ensure_utc(updates.get("due_date", project.get("due_date")))
        if eff_start and eff_due and eff_due < eff_start:
            raise ValidationError("Project due date cannot be earlier than start date")

        if not updates:
            stats = self.repo.task_stats_map([p_oid]).get(p_oid, (0, 0))
            return self._serialize(project, stats)

        updates["updated_at"] = utc_now()
        updated = self.repo.update(p_oid, updates) or project
        self._log(
            project["workspace_id"],
            p_oid,
            user["_id"],
            ActivityAction.PROJECT_UPDATED,
            f"Updated project '{updated['name']}'",
            {"fields": sorted(updates.keys())},
        )
        invalidate_workspace_caches(self.redis, str(project["workspace_id"]), str(p_oid))
        stats = self.repo.task_stats_map([p_oid]).get(p_oid, (0, 0))
        return self._serialize(updated, stats)

    def archive(self, user: dict[str, Any], project_id: str) -> dict[str, Any]:
        p_oid = to_object_id(project_id, "project_id")
        project = self.repo.find_by_id(p_oid)
        if not project:
            raise NotFoundError("Project not found")
        self.ws_service.require_member(project["workspace_id"], user["_id"], WorkspaceRole.ADMIN)

        updated = self.repo.update(
            p_oid, {"status": ProjectStatus.ARCHIVED.value, "updated_at": utc_now()}
        ) or project
        self._log(
            project["workspace_id"],
            p_oid,
            user["_id"],
            ActivityAction.PROJECT_ARCHIVED,
            f"Archived project '{updated['name']}'",
        )
        invalidate_workspace_caches(self.redis, str(project["workspace_id"]), str(p_oid))
        stats = self.repo.task_stats_map([p_oid]).get(p_oid, (0, 0))
        return self._serialize(updated, stats)

    def delete(self, user: dict[str, Any], project_id: str) -> None:
        p_oid = to_object_id(project_id, "project_id")
        project = self.repo.find_by_id(p_oid)
        if not project:
            raise NotFoundError("Project not found")
        self.ws_service.require_member(project["workspace_id"], user["_id"], WorkspaceRole.ADMIN)

        ws_id = project["workspace_id"]
        self.repo.delete_cascade(p_oid)
        invalidate_workspace_caches(self.redis, str(ws_id), str(p_oid))

    # Project members
    def list_members(self, user: dict[str, Any], project_id: str) -> list[dict[str, Any]]:
        p_oid = to_object_id(project_id, "project_id")
        project = self.repo.find_by_id(p_oid)
        if not project:
            raise NotFoundError("Project not found")
        self.ws_service.require_member(project["workspace_id"], user["_id"])

        memberships = self.repo.list_members(p_oid)
        users_map = self.user_repo.find_by_ids([m["user_id"] for m in memberships])
        return [
            {
                "id": str(m["_id"]),
                "project_id": str(m["project_id"]),
                "user": UserSummary(**user_summary(users_map[m["user_id"]])).model_dump(),
                "added_at": ensure_utc(m["added_at"]),
            }
            for m in memberships
            if m["user_id"] in users_map
        ]

    def add_member(self, actor: dict[str, Any], project_id: str, target_user_id: str) -> dict[str, Any]:
        p_oid = to_object_id(project_id, "project_id")
        u_oid = to_object_id(target_user_id, "user_id")
        project = self.repo.find_by_id(p_oid)
        if not project:
            raise NotFoundError("Project not found")
        self.ws_service.require_member(project["workspace_id"], actor["_id"], WorkspaceRole.ADMIN)

        # Target must already belong to the workspace
        if not self.ws_service.repo.get_membership(project["workspace_id"], u_oid):
            raise ValidationError("User must be a member of the workspace before joining the project")
        target_user = self.user_repo.find_by_id(u_oid)
        if not target_user:
            raise NotFoundError("User not found")

        now = utc_now()
        try:
            doc = self.repo.add_member({"project_id": p_oid, "user_id": u_oid, "added_at": now})
        except DuplicateKeyError as exc:
            raise ConflictError("User is already assigned to this project") from exc

        self._log(
            project["workspace_id"],
            p_oid,
            actor["_id"],
            ActivityAction.PROJECT_MEMBER_ADDED,
            f"Added {target_user['full_name']} to project '{project['name']}'",
        )
        invalidate_workspace_caches(self.redis, str(project["workspace_id"]), str(p_oid))
        return {
            "id": str(doc["_id"]),
            "project_id": str(p_oid),
            "user": UserSummary(**user_summary(target_user)).model_dump(),
            "added_at": ensure_utc(now),
        }

    def remove_member(self, actor: dict[str, Any], project_id: str, target_user_id: str) -> None:
        p_oid = to_object_id(project_id, "project_id")
        u_oid = to_object_id(target_user_id, "user_id")
        project = self.repo.find_by_id(p_oid)
        if not project:
            raise NotFoundError("Project not found")
        self.ws_service.require_member(project["workspace_id"], actor["_id"], WorkspaceRole.ADMIN)

        removed = self.repo.remove_member(p_oid, u_oid)
        if not removed:
            raise NotFoundError("User is not a member of this project")
        target_user = self.user_repo.find_by_id(u_oid)
        self._log(
            project["workspace_id"],
            p_oid,
            actor["_id"],
            ActivityAction.PROJECT_MEMBER_REMOVED,
            f"Removed {target_user['full_name'] if target_user else 'member'} from project '{project['name']}'",
        )
        invalidate_workspace_caches(self.redis, str(project["workspace_id"]), str(p_oid))
