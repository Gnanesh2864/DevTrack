"""Repository for tasks, comments, activities, and atomic counters."""

from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database


class TaskRepository:
    def __init__(self, db: Database[dict[str, Any]]) -> None:
        self.tasks = db.tasks
        self.comments = db.comments
        self.activities = db.activities
        self.counters = db.counters

    def next_task_number(self, project_id: ObjectId) -> int:
        counter = self.counters.find_one_and_update(
            {"_id": f"task_seq:{project_id}"},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(counter["seq"])

    def max_position(self, project_id: ObjectId, status: str) -> int:
        doc = self.tasks.find_one(
            {"project_id": project_id, "status": status},
            sort=[("position", -1)],
            projection={"position": 1},
        )
        return int(doc["position"]) + 1 if doc else 0

    def find_by_id(self, task_id: ObjectId) -> dict[str, Any] | None:
        return self.tasks.find_one({"_id": task_id})

    def list_paginated(
        self,
        query: dict[str, Any],
        sort_spec: list[tuple[str, int]],
        skip: int,
        limit: int,
    ) -> tuple[list[dict[str, Any]], int]:
        total = int(self.tasks.count_documents(query))
        items = list(self.tasks.find(query).sort(sort_spec).skip(skip).limit(limit))
        return items, total

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = self.tasks.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    def update(self, task_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        self.tasks.update_one({"_id": task_id}, {"$set": updates})
        return self.find_by_id(task_id)

    def shift_positions_for_move(
        self,
        project_id: ObjectId,
        target_status: str,
        target_position: int,
        task_id: ObjectId,
    ) -> int:
        """Reindex tasks in the destination column cleanly around the moved task.

        Returns the clamped zero-based position assigned to the moved task.
        """
        siblings = list(
            self.tasks.find(
                {
                    "project_id": project_id,
                    "status": target_status,
                    "_id": {"$ne": task_id},
                }
            ).sort([("position", 1), ("updated_at", 1)])
        )
        clamped_pos = max(0, min(target_position, len(siblings)))
        siblings.insert(clamped_pos, {"_id": task_id})
        for idx, sibling in enumerate(siblings):
            if sibling["_id"] == task_id:
                continue
            self.tasks.update_one({"_id": sibling["_id"]}, {"$set": {"position": idx}})
        return clamped_pos

    def delete_cascade(self, task_id: ObjectId) -> None:
        self.comments.delete_many({"task_id": task_id})
        self.activities.delete_many({"task_id": task_id})
        self.tasks.delete_one({"_id": task_id})

    def comment_counts_map(self, task_ids: list[ObjectId]) -> dict[ObjectId, int]:
        if not task_ids:
            return {}
        pipeline = [
            {"$match": {"task_id": {"$in": task_ids}}},
            {"$group": {"_id": "$task_id", "count": {"$sum": 1}}},
        ]
        return {row["_id"]: int(row["count"]) for row in self.comments.aggregate(pipeline)}


class CommentRepository:
    def __init__(self, db: Database[dict[str, Any]]) -> None:
        self.comments = db.comments

    def find_by_id(self, comment_id: ObjectId) -> dict[str, Any] | None:
        return self.comments.find_one({"_id": comment_id})

    def list_by_task(self, task_id: ObjectId) -> list[dict[str, Any]]:
        return list(self.comments.find({"task_id": task_id}).sort("created_at", 1))

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = self.comments.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    def update(self, comment_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        self.comments.update_one({"_id": comment_id}, {"$set": updates})
        return self.find_by_id(comment_id)

    def delete(self, comment_id: ObjectId) -> None:
        self.comments.delete_one({"_id": comment_id})


class ActivityRepository:
    def __init__(self, db: Database[dict[str, Any]]) -> None:
        self.activities = db.activities

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = self.activities.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    def list_paginated(
        self,
        query: dict[str, Any],
        skip: int,
        limit: int,
    ) -> tuple[list[dict[str, Any]], int]:
        total = int(self.activities.count_documents(query))
        items = list(self.activities.find(query).sort("created_at", -1).skip(skip).limit(limit))
        return items, total
