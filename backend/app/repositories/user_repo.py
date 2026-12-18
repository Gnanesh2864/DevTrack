"""Repository for user documents and refresh tokens."""

from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo.database import Database

from app.utils.helpers import escape_regex


class UserRepository:
    def __init__(self, db: Database[dict[str, Any]]) -> None:
        self.users = db.users
        self.refresh_tokens = db.refresh_tokens

    def find_by_id(self, user_id: ObjectId) -> dict[str, Any] | None:
        return self.users.find_one({"_id": user_id})

    def find_by_ids(self, user_ids: list[ObjectId]) -> dict[ObjectId, dict[str, Any]]:
        if not user_ids:
            return {}
        unique_ids = list({uid for uid in user_ids if uid is not None})
        docs = self.users.find({"_id": {"$in": unique_ids}})
        return {doc["_id"]: doc for doc in docs}

    def find_by_email(self, email: str) -> dict[str, Any] | None:
        return self.users.find_one({"email": email.strip().lower()})

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        if not query.strip():
            return list(self.users.find({"is_active": True}).sort("full_name", 1).limit(limit))
        safe = escape_regex(query)
        return list(
            self.users.find(
                {
                    "is_active": True,
                    "$or": [
                        {"email": {"$regex": safe, "$options": "i"}},
                        {"full_name": {"$regex": safe, "$options": "i"}},
                    ],
                }
            )
            .sort("full_name", 1)
            .limit(limit)
        )

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = self.users.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    def update(self, user_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        self.users.update_one({"_id": user_id}, {"$set": updates})
        return self.find_by_id(user_id)

    # Refresh tokens
    def store_refresh_token(self, user_id: ObjectId, token_hash: str, expires_at: datetime) -> None:
        self.refresh_tokens.insert_one(
            {
                "user_id": user_id,
                "token_hash": token_hash,
                "expires_at": expires_at,
                "revoked": False,
                "created_at": datetime.now(expires_at.tzinfo),
            }
        )

    def find_refresh_token_by_hash(self, token_hash: str) -> dict[str, Any] | None:
        return self.refresh_tokens.find_one({"token_hash": token_hash})

    def find_valid_refresh_token(self, token_hash: str, now: datetime) -> dict[str, Any] | None:
        return self.refresh_tokens.find_one(
            {
                "token_hash": token_hash,
                "revoked": False,
                "expires_at": {"$gt": now},
            }
        )

    def revoke_refresh_token(self, token_hash: str) -> None:
        self.refresh_tokens.update_one({"token_hash": token_hash}, {"$set": {"revoked": True}})

    def revoke_all_user_tokens(self, user_id: ObjectId) -> None:
        self.refresh_tokens.update_many({"user_id": user_id, "revoked": False}, {"$set": {"revoked": True}})
