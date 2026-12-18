"""Workspace CRUD, RBAC enforcement, membership management, and cached summaries."""

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.security import utc_now
from app.database.redis import RedisManager
from app.models.enums import ActivityAction, ProjectStatus, TaskStatus, WorkspaceRole
from app.repositories.task_repo import ActivityRepository
from app.repositories.user_repo import UserRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.schemas.auth import UserSummary
from app.schemas.domain import (
    WorkspaceCreateRequest,
    WorkspaceMemberAddRequest,
    WorkspaceMemberRoleUpdateRequest,
    WorkspaceUpdateRequest,
)
from app.services.serializers import invalidate_workspace_caches, user_summary
from app.utils.helpers import ensure_utc, sanitize_text, slugify, to_object_id

ROLE_LEVEL = {
    WorkspaceRole.MEMBER.value: 1,
    WorkspaceRole.ADMIN.value: 2,
    WorkspaceRole.OWNER.value: 3,
}


class WorkspaceService:
    def __init__(self, db: Database[dict[str, Any]], redis_mgr: RedisManager) -> None:
        self.db = db
        self.redis = redis_mgr
        self.repo = WorkspaceRepository(db)
        self.user_repo = UserRepository(db)
        self.activity_repo = ActivityRepository(db)

    def _log(
        self,
        workspace_id: ObjectId,
        actor_id: ObjectId,
        action: ActivityAction,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.activity_repo.create(
            {
                "workspace_id": workspace_id,
                "project_id": None,
                "task_id": None,
                "task_identifier": None,
                "actor_id": actor_id,
                "action": action.value,
                "message": message,
                "metadata": metadata or {},
                "created_at": utc_now(),
            }
        )

    def require_member(
        self,
        workspace_id: ObjectId,
        user_id: ObjectId,
        min_role: WorkspaceRole = WorkspaceRole.MEMBER,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        workspace = self.repo.find_by_id(workspace_id)
        if not workspace:
            raise NotFoundError("Workspace not found")
        membership = self.repo.get_membership(workspace_id, user_id)
        if not membership:
            raise ForbiddenError("You are not a member of this workspace")
        if ROLE_LEVEL.get(membership["role"], 0) < ROLE_LEVEL.get(min_role.value, 1):
            raise ForbiddenError(f"Requires {min_role.value} role or higher in this workspace")
        return workspace, membership

    def _serialize(self, ws: dict[str, Any], role: str) -> dict[str, Any]:
        ws_id = ws["_id"]
        return {
            "id": str(ws_id),
            "name": ws["name"],
            "slug": ws["slug"],
            "description": ws.get("description", ""),
            "owner_id": str(ws["owner_id"]),
            "current_user_role": role,
            "member_count": self.repo.count_members(ws_id),
            "project_count": self.repo.count_projects(ws_id),
            "created_at": ensure_utc(ws["created_at"]),
            "updated_at": ensure_utc(ws["updated_at"]),
        }

    def _unique_slug(self, name: str) -> str:
        base = slugify(name)
        candidate = base
        suffix = 2
        while self.repo.find_by_slug(candidate):
            candidate = f"{base}-{suffix}"
            suffix += 1
        return candidate

    def list_for_user(self, user: dict[str, Any]) -> list[dict[str, Any]]:
        memberships = self.repo.list_user_memberships(user["_id"])
        role_map = {m["workspace_id"]: m["role"] for m in memberships}
        workspaces = self.repo.list_workspaces_by_ids(list(role_map.keys()))
        return [self._serialize(ws, role_map[ws["_id"]]) for ws in workspaces]

    def create(self, user: dict[str, Any], data: WorkspaceCreateRequest) -> dict[str, Any]:
        now = utc_now()
        name = sanitize_text(data.name)
        slug = self._unique_slug(name)
        ws = self.repo.create(
            {
                "name": name,
                "slug": slug,
                "description": sanitize_text(data.description),
                "owner_id": user["_id"],
                "created_at": now,
                "updated_at": now,
            }
        )
        self.repo.add_member(
            {
                "workspace_id": ws["_id"],
                "user_id": user["_id"],
                "role": WorkspaceRole.OWNER.value,
                "joined_at": now,
            }
        )
        self._log(
            ws["_id"],
            user["_id"],
            ActivityAction.WORKSPACE_CREATED,
            f"Created workspace '{name}'",
        )
        return self._serialize(ws, WorkspaceRole.OWNER.value)

    def get(self, user: dict[str, Any], workspace_id: str) -> dict[str, Any]:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        ws, membership = self.require_member(ws_oid, user["_id"])
        return self._serialize(ws, membership["role"])

    def update(self, user: dict[str, Any], workspace_id: str, data: WorkspaceUpdateRequest) -> dict[str, Any]:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        ws, membership = self.require_member(ws_oid, user["_id"], WorkspaceRole.ADMIN)

        updates: dict[str, Any] = {}
        if data.name is not None:
            updates["name"] = sanitize_text(data.name)
        if data.description is not None:
            updates["description"] = sanitize_text(data.description)
        if not updates:
            return self._serialize(ws, membership["role"])

        updates["updated_at"] = utc_now()
        updated = self.repo.update(ws_oid, updates) or ws
        self._log(
            ws_oid,
            user["_id"],
            ActivityAction.WORKSPACE_UPDATED,
            f"Updated workspace settings for '{updated['name']}'",
        )
        invalidate_workspace_caches(self.redis, str(ws_oid))
        return self._serialize(updated, membership["role"])

    def delete(self, user: dict[str, Any], workspace_id: str) -> None:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        self.require_member(ws_oid, user["_id"], WorkspaceRole.OWNER)
        self.repo.delete_cascade(ws_oid)
        invalidate_workspace_caches(self.redis, str(ws_oid))

    def get_summary(self, user: dict[str, Any], workspace_id: str) -> dict[str, Any]:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        ws, _ = self.require_member(ws_oid, user["_id"])
        cache_key = f"ws:summary:{workspace_id}"
        cached = self.redis.get_json(cache_key)
        if cached is not None:
            return cached

        now = datetime.now(timezone.utc)
        member_count = self.repo.count_members(ws_oid)
        project_count = self.db.projects.count_documents({"workspace_id": ws_oid})
        active_project_count = self.db.projects.count_documents(
            {"workspace_id": ws_oid, "status": ProjectStatus.ACTIVE.value}
        )
        task_count = self.db.tasks.count_documents({"workspace_id": ws_oid})
        completed_task_count = self.db.tasks.count_documents(
            {"workspace_id": ws_oid, "status": TaskStatus.DONE.value}
        )
        overdue_task_count = self.db.tasks.count_documents(
            {
                "workspace_id": ws_oid,
                "status": {"$ne": TaskStatus.DONE.value},
                "due_date": {"$lt": now},
            }
        )
        rate = round((completed_task_count / task_count) * 100, 1) if task_count else 0.0
        summary = {
            "workspace_id": str(ws_oid),
            "name": ws["name"],
            "member_count": int(member_count),
            "project_count": int(project_count),
            "active_project_count": int(active_project_count),
            "task_count": int(task_count),
            "completed_task_count": int(completed_task_count),
            "overdue_task_count": int(overdue_task_count),
            "completion_rate": rate,
        }
        self.redis.set_json(cache_key, summary)
        return summary

    # Members
    def list_members(self, user: dict[str, Any], workspace_id: str) -> list[dict[str, Any]]:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        self.require_member(ws_oid, user["_id"])
        memberships = self.repo.list_members(ws_oid)
        users_map = self.user_repo.find_by_ids([m["user_id"] for m in memberships])
        result: list[dict[str, Any]] = []
        for m in memberships:
            u = users_map.get(m["user_id"])
            if not u:
                continue
            result.append(
                {
                    "id": str(m["_id"]),
                    "workspace_id": str(m["workspace_id"]),
                    "user": UserSummary(**user_summary(u)).model_dump(),
                    "role": m["role"],
                    "joined_at": ensure_utc(m["joined_at"]),
                }
            )
        return result

    def add_member(
        self,
        actor: dict[str, Any],
        workspace_id: str,
        data: WorkspaceMemberAddRequest,
    ) -> dict[str, Any]:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        _, actor_membership = self.require_member(ws_oid, actor["_id"], WorkspaceRole.ADMIN)

        # Only Owner can grant Owner role
        if data.role == WorkspaceRole.OWNER and actor_membership["role"] != WorkspaceRole.OWNER.value:
            raise ForbiddenError("Only workspace owners can assign the owner role")

        target_user = self.user_repo.find_by_email(data.email)
        if not target_user:
            raise NotFoundError(f"No registered DevTrack user found with email '{data.email}'")

        now = utc_now()
        try:
            membership = self.repo.add_member(
                {
                    "workspace_id": ws_oid,
                    "user_id": target_user["_id"],
                    "role": data.role.value,
                    "joined_at": now,
                }
            )
        except DuplicateKeyError as exc:
            raise ConflictError("User is already a member of this workspace") from exc

        self._log(
            ws_oid,
            actor["_id"],
            ActivityAction.MEMBER_ADDED,
            f"Added {target_user['full_name']} as {data.role.value}",
            {"target_user_id": str(target_user["_id"]), "role": data.role.value},
        )
        invalidate_workspace_caches(self.redis, str(ws_oid))
        return {
            "id": str(membership["_id"]),
            "workspace_id": str(ws_oid),
            "user": UserSummary(**user_summary(target_user)).model_dump(),
            "role": membership["role"],
            "joined_at": ensure_utc(now),
        }

    def update_member_role(
        self,
        actor: dict[str, Any],
        workspace_id: str,
        target_user_id: str,
        data: WorkspaceMemberRoleUpdateRequest,
    ) -> dict[str, Any]:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        target_oid = to_object_id(target_user_id, "user_id")
        _, actor_membership = self.require_member(ws_oid, actor["_id"], WorkspaceRole.ADMIN)

        target_membership = self.repo.get_membership(ws_oid, target_oid)
        if not target_membership:
            raise NotFoundError("Member not found in this workspace")

        # Only Owner can modify an Owner or promote to Owner
        if (
            target_membership["role"] == WorkspaceRole.OWNER.value
            or data.role == WorkspaceRole.OWNER
        ) and actor_membership["role"] != WorkspaceRole.OWNER.value:
            raise ForbiddenError("Only workspace owners can manage owner roles")

        # Prevent removing the last owner
        if (
            target_membership["role"] == WorkspaceRole.OWNER.value
            and data.role != WorkspaceRole.OWNER
            and self.repo.count_owners(ws_oid) <= 1
        ):
            raise ValidationError("A workspace must have at least one owner")

        updated = self.repo.update_member_role(ws_oid, target_oid, data.role.value)
        target_user = self.user_repo.find_by_id(target_oid)
        self._log(
            ws_oid,
            actor["_id"],
            ActivityAction.MEMBER_ROLE_UPDATED,
            f"Changed {target_user['full_name'] if target_user else 'member'}'s role to {data.role.value}",
            {"target_user_id": target_user_id, "role": data.role.value},
        )
        invalidate_workspace_caches(self.redis, str(ws_oid))
        return {
            "id": str(updated["_id"]),
            "workspace_id": str(ws_oid),
            "user": UserSummary(**user_summary(target_user)).model_dump(),
            "role": updated["role"],
            "joined_at": ensure_utc(updated["joined_at"]),
        }

    def remove_member(
        self,
        actor: dict[str, Any],
        workspace_id: str,
        target_user_id: str,
    ) -> None:
        ws_oid = to_object_id(workspace_id, "workspace_id")
        target_oid = to_object_id(target_user_id, "user_id")
        _, actor_membership = self.require_member(ws_oid, actor["_id"])

        target_membership = self.repo.get_membership(ws_oid, target_oid)
        if not target_membership:
            raise NotFoundError("Member not found in this workspace")

        is_self = actor["_id"] == target_oid
        if not is_self and ROLE_LEVEL[actor_membership["role"]] < ROLE_LEVEL[WorkspaceRole.ADMIN.value]:
            raise ForbiddenError("Only admins or owners can remove other members")

        if (
            target_membership["role"] == WorkspaceRole.OWNER.value
            and actor_membership["role"] != WorkspaceRole.OWNER.value
        ):
            raise ForbiddenError("Only workspace owners can remove an owner")

        if target_membership["role"] == WorkspaceRole.OWNER.value and self.repo.count_owners(ws_oid) <= 1:
            raise ValidationError("Cannot remove the last owner from the workspace")

        target_user = self.user_repo.find_by_id(target_oid)
        self.repo.remove_member(ws_oid, target_oid)
        self._log(
            ws_oid,
            actor["_id"],
            ActivityAction.MEMBER_REMOVED,
            f"Removed {target_user['full_name'] if target_user else 'member'} from workspace",
            {"target_user_id": target_user_id},
        )
        invalidate_workspace_caches(self.redis, str(ws_oid))
