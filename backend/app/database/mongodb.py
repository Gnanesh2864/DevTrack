"""MongoDB connection management, index initialization, and health checks."""

import logging
from typing import Any

from pymongo import ASCENDING, DESCENDING, TEXT, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class MongoManager:
    """Manages synchronous PyMongo client lifecycle and database indexes."""

    def __init__(self) -> None:
        self.client: MongoClient[dict[str, Any]] | None = None
        self.db: Database[dict[str, Any]] | None = None

    def connect(self, client_override: Any = None, db_name_override: str | None = None) -> Database[dict[str, Any]]:
        """Initialize the MongoDB client (or injected test client) and ensure indexes."""
        settings = get_settings()
        db_name = db_name_override or settings.mongodb_db_name

        if client_override is not None:
            self.client = client_override
            self.db = self.client[db_name]
            self.ensure_indexes()
            return self.db

        if settings.use_in_memory_db and not settings.is_production:
            import mongomock

            logger.warning(
                "USE_IN_MEMORY_DB=true: running with mongomock (non-persistent development mode)."
            )
            self.client = mongomock.MongoClient()
            self.db = self.client[db_name]
            self.ensure_indexes()
            return self.db

        self.client = MongoClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
            tz_aware=True,
        )
        self.db = self.client[db_name]
        try:
            self.client.admin.command("ping")
            self.ensure_indexes()
            logger.info("Connected to MongoDB database '%s'", db_name)
        except PyMongoError as exc:
            logger.error("MongoDB connection check failed: %s", exc)
        return self.db

    def disconnect(self) -> None:
        if self.client is not None:
            self.client.close()
        self.client = None
        self.db = None

    def get_db(self) -> Database[dict[str, Any]]:
        if self.db is None:
            return self.connect()
        return self.db

    def ping(self) -> bool:
        if self.client is None:
            return False
        try:
            self.client.admin.command("ping")
            return True
        except Exception:
            return False

    def ensure_indexes(self) -> None:
        """Create required indexes for uniqueness, filtering, search, and TTL."""
        if self.db is None:
            return

        # users
        self.db.users.create_index([("email", ASCENDING)], unique=True, name="idx_users_email_unique")

        # workspaces
        self.db.workspaces.create_index([("slug", ASCENDING)], unique=True, name="idx_workspaces_slug_unique")
        self.db.workspaces.create_index([("owner_id", ASCENDING)], name="idx_workspaces_owner")

        # workspace_members
        self.db.workspace_members.create_index(
            [("workspace_id", ASCENDING), ("user_id", ASCENDING)],
            unique=True,
            name="idx_ws_members_unique",
        )
        self.db.workspace_members.create_index([("user_id", ASCENDING)], name="idx_ws_members_user")

        # projects
        self.db.projects.create_index(
            [("workspace_id", ASCENDING), ("key", ASCENDING)],
            unique=True,
            name="idx_projects_ws_key_unique",
        )
        self.db.projects.create_index(
            [("workspace_id", ASCENDING), ("status", ASCENDING)],
            name="idx_projects_ws_status",
        )

        # project_members
        self.db.project_members.create_index(
            [("project_id", ASCENDING), ("user_id", ASCENDING)],
            unique=True,
            name="idx_proj_members_unique",
        )
        self.db.project_members.create_index([("user_id", ASCENDING)], name="idx_proj_members_user")

        # tasks — identifiers are unique per workspace so separate tenants can reuse keys like CORE-1 / REL-1
        self.db.tasks.create_index(
            [("workspace_id", ASCENDING), ("identifier", ASCENDING)],
            unique=True,
            name="idx_tasks_ws_identifier_unique",
        )
        self.db.tasks.create_index(
            [("project_id", ASCENDING), ("status", ASCENDING), ("position", ASCENDING)],
            name="idx_tasks_board",
        )
        self.db.tasks.create_index(
            [("workspace_id", ASCENDING), ("status", ASCENDING)],
            name="idx_tasks_ws_status",
        )
        self.db.tasks.create_index(
            [("workspace_id", ASCENDING), ("assignee_id", ASCENDING)],
            name="idx_tasks_ws_assignee",
        )
        self.db.tasks.create_index(
            [("workspace_id", ASCENDING), ("priority", ASCENDING)],
            name="idx_tasks_ws_priority",
        )
        self.db.tasks.create_index(
            [("workspace_id", ASCENDING), ("priority_rank", DESCENDING)],
            name="idx_tasks_ws_priority_rank",
        )
        self.db.tasks.create_index(
            [("workspace_id", ASCENDING), ("due_date", ASCENDING)],
            name="idx_tasks_ws_due_date",
        )
        self.db.tasks.create_index(
            [("workspace_id", ASCENDING), ("labels", ASCENDING)],
            name="idx_tasks_ws_labels",
        )
        self.db.tasks.create_index(
            [("workspace_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_tasks_ws_created",
        )
        try:
            self.db.tasks.create_index(
                [("title", TEXT), ("description", TEXT), ("identifier", TEXT)],
                name="idx_tasks_text_search",
            )
        except Exception as exc:
            # mongomock may skip compound text index creation in older versions
            logger.debug("Text index skipped or unsupported: %s", exc)

        # comments
        self.db.comments.create_index(
            [("task_id", ASCENDING), ("created_at", ASCENDING)],
            name="idx_comments_task_created",
        )

        # activities
        self.db.activities.create_index(
            [("workspace_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_activities_ws_created",
        )
        self.db.activities.create_index(
            [("project_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_activities_proj_created",
        )
        self.db.activities.create_index(
            [("task_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_activities_task_created",
        )

        # refresh_tokens
        self.db.refresh_tokens.create_index(
            [("token_hash", ASCENDING)],
            unique=True,
            name="idx_refresh_token_hash_unique",
        )
        self.db.refresh_tokens.create_index([("user_id", ASCENDING)], name="idx_refresh_user")
        try:
            self.db.refresh_tokens.create_index(
                [("expires_at", ASCENDING)],
                expireAfterSeconds=0,
                name="idx_refresh_expires_ttl",
            )
        except Exception as exc:
            logger.debug("TTL index skipped: %s", exc)


mongo_manager = MongoManager()


def get_database() -> Database[dict[str, Any]]:
    """FastAPI dependency returning active MongoDB database instance."""
    return mongo_manager.get_db()
