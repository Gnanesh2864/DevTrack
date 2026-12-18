"""User profile and user lookup routes."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.dependencies import RedisManager, get_current_user, get_database, get_redis
from app.schemas.auth import (
    PasswordChangeRequest,
    UserResponse,
    UserSummary,
    UserUpdateRequest,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService
from app.services.serializers import user_response

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_profile(current_user: dict[str, Any] = Depends(get_current_user)) -> UserResponse:
    return UserResponse(**user_response(current_user))


@router.patch("/me", response_model=UserResponse)
def update_profile(
    payload: UserUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> UserResponse:
    service = AuthService(db, redis_mgr)
    return UserResponse(**service.update_profile(current_user, payload))


@router.post("/me/change-password", response_model=MessageResponse)
def change_password(
    payload: PasswordChangeRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> MessageResponse:
    service = AuthService(db, redis_mgr)
    service.change_password(current_user, payload)
    return MessageResponse(message="Password updated successfully. Please sign in again on other devices.")


@router.get("/search", response_model=list[UserSummary])
def search_users(
    q: str = Query(min_length=2, max_length=100),
    limit: int = Query(default=8, ge=1, le=10),
    _: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> list[UserSummary]:
    service = AuthService(db, redis_mgr)
    return [UserSummary(**u) for u in service.search_users(query=q, limit=limit)]
