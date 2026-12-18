"""Repository for projects and project memberships."""

from typing import Any

from bson import ObjectId
from pymongo.database import Database


class ProjectRepository:
    def __init__(self, db: Database[dict[str, Any]]) -> None:
        self.projects = db.projects
        self.members = db.project_members
        self.tasks = db.tasks
        self.comments = db.comments
        self.activities = db.activities
        self.counters = db.counters

    def find_by_id(self, project_id: ObjectId) -> dict[str, Any] | None:
        return self.projects.find_one({"_id": project_id})

    def find_by_ids(self, project_ids: list[ObjectId]) -> dict[ObjectId, dict[str, Any]]:
        if not project_ids:
            return {}
        unique_ids = list({pid for pid in project_ids if pid is not None})
        return {doc["_id"]: doc for doc in self.projects.find({"_id": {"$in": unique_ids}})}

    def find_by_key(self, workspace_id: ObjectId, key: str) -> dict[str, Any] | None:
        return self.projects.find_one({"workspace_id": workspace_id, "key": key.upper()})

    def list_by_workspace(self, workspace_id: ObjectId, status: str | None = None) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"workspace_id": workspace_id}
        if status:
            query["status"] = status
        return list(self.projects.find(query).sort("created_at", -1))

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = self.projects.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    def update(self, project_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        self.projects.update_one({"_id": project_id}, {"$set": updates})
        return self.find_by_id(project_id)

    def delete_cascade(self, project_id: ObjectId) -> None:
        task_ids = [t["_id"] for t in self.tasks.find({"project_id": project_id}, {"_id": 1})]
        if task_ids:
            self.comments.delete_many({"task_id": {"$in": task_ids}})
        self.tasks.delete_many({"project_id": project_id})
        self.activities.delete_many({"project_id": project_id})
        self.members.delete_many({"project_id": project_id})
        self.counters.delete_one({"_id": f"task_seq:{project_id}"})
        self.projects.delete_one({"_id": project_id})

    # Members
    def get_membership(self, project_id: ObjectId, user_id: ObjectId) -> dict[str, Any] | None:
        return self.members.find_one({"project_id": project_id, "user_id": user_id})

    def list_members(self, project_id: ObjectId) -> list[dict[str, Any]]:
        return list(self.members.find({"project_id": project_id}).sort("added_at", 1))

    def add_member(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = self.members.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    def remove_member(self, project_id: ObjectId, user_id: ObjectId) -> int:
        res = self.members.delete_one({"project_id": project_id, "user_id": user_id})
        return int(res.deleted_count)

    def count_members(self, project_id: ObjectId) -> int:
        return int(self.members.count_documents({"project_id": project_id}))

    def task_stats_map(self, project_ids: list[ObjectId]) -> dict[ObjectId, tuple[int, int]]:
        """Return mapping of project_id -> (total_tasks, completed_tasks)."""
        if not project_ids:
            return {}
        pipeline = [
            {"$match": {"project_id": {"$in": project_ids}}},
            {
                "$group": {
                    "_id": "$project_id",
                    "total": {"$sum": 1},
                    "completed": {
                        "$sum": {"$cond": [{"$eq": ["$status", "done"]}, 1, 0]}
                    },
                }
            },
        ]
        stats: dict[ObjectId, tuple[int, int]] = {}
        for row in self.tasks.aggregate(pipeline):
            stats[row["_id"]] = (int(row["total"]), int(row["completed"]))
        return stats
