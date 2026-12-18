"""FastAPI dependencies for authentication, workspace RBAC, and DB access."""

from typing import Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.core.exceptions import UnauthorizedError
from app.core.security import decode_token
from app.database.mongodb import get_database
from app.database.redis import RedisManager, get_redis
from app.utils.helpers import to_object_id

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Database[dict[str, Any]] = Depends(get_database),
) -> dict[str, Any]:
    """Authenticate request via short-lived Bearer JWT and return active user document."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer authentication token")

    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid authentication token")

    user_oid = to_object_id(user_id, "user_id")
    user = db.users.find_one({"_id": user_oid})
    if not user or not user.get("is_active", True):
        raise UnauthorizedError("User account not found or deactivated")

    return user


__all__ = ["get_current_user", "get_database", "get_redis", "RedisManager"]
