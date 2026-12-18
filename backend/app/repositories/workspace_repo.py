"""Repository for workspaces and workspace memberships."""

from typing import Any

from bson import ObjectId
from pymongo.database import Database


class WorkspaceRepository:
    def __init__(self, db: Database[dict[str, Any]]) -> None:
        self.workspaces = db.workspaces
        self.members = db.workspace_members
        self.projects = db.projects
        self.project_members = db.project_members
        self.tasks = db.tasks
        self.comments = db.comments
        self.activities = db.activities
        self.counters = db.counters

    def find_by_id(self, workspace_id: ObjectId) -> dict[str, Any] | None:
        return self.workspaces.find_one({"_id": workspace_id})

    def find_by_slug(self, slug: str) -> dict[str, Any] | None:
        return self.workspaces.find_one({"slug": slug})

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = self.workspaces.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    def update(self, workspace_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        self.workspaces.update_one({"_id": workspace_id}, {"$set": updates})
        return self.find_by_id(workspace_id)

    def delete_cascade(self, workspace_id: ObjectId) -> None:
        project_ids = [p["_id"] for p in self.projects.find({"workspace_id": workspace_id}, {"_id": 1})]
        task_ids = [t["_id"] for t in self.tasks.find({"workspace_id": workspace_id}, {"_id": 1})]
        if task_ids:
            self.comments.delete_many({"task_id": {"$in": task_ids}})
        self.tasks.delete_many({"workspace_id": workspace_id})
        if project_ids:
            self.project_members.delete_many({"project_id": {"$in": project_ids}})
            self.counters.delete_many({"_id": {"$in": [f"task_seq:{pid}" for pid in project_ids]}})
        self.projects.delete_many({"workspace_id": workspace_id})
        self.activities.delete_many({"workspace_id": workspace_id})
        self.members.delete_many({"workspace_id": workspace_id})
        self.workspaces.delete_one({"_id": workspace_id})

    # Memberships
    def list_user_memberships(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return list(self.members.find({"user_id": user_id}))

    def list_workspaces_by_ids(self, workspace_ids: list[ObjectId]) -> list[dict[str, Any]]:
        if not workspace_ids:
            return []
        return list(self.workspaces.find({"_id": {"$in": workspace_ids}}).sort("created_at", -1))

    def get_membership(self, workspace_id: ObjectId, user_id: ObjectId) -> dict[str, Any] | None:
        return self.members.find_one({"workspace_id": workspace_id, "user_id": user_id})

    def list_members(self, workspace_id: ObjectId) -> list[dict[str, Any]]:
        return list(self.members.find({"workspace_id": workspace_id}).sort("joined_at", 1))

    def add_member(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = self.members.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    def update_member_role(self, workspace_id: ObjectId, user_id: ObjectId, role: str) -> dict[str, Any] | None:
        self.members.update_one(
            {"workspace_id": workspace_id, "user_id": user_id},
            {"$set": {"role": role}},
        )
        return self.get_membership(workspace_id, user_id)

    def remove_member(self, workspace_id: ObjectId, user_id: ObjectId) -> int:
        # Remove from project memberships inside this workspace too
        project_ids = [p["_id"] for p in self.projects.find({"workspace_id": workspace_id}, {"_id": 1})]
        if project_ids:
            self.project_members.delete_many({"project_id": {"$in": project_ids}, "user_id": user_id})
        res = self.members.delete_one({"workspace_id": workspace_id, "user_id": user_id})
        return int(res.deleted_count)

    def count_members(self, workspace_id: ObjectId) -> int:
        return int(self.members.count_documents({"workspace_id": workspace_id}))

    def count_owners(self, workspace_id: ObjectId) -> int:
        return int(self.members.count_documents({"workspace_id": workspace_id, "role": "owner"}))

    def count_projects(self, workspace_id: ObjectId) -> int:
        return int(self.projects.count_documents({"workspace_id": workspace_id}))
