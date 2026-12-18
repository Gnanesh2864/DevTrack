"""Task comment endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from app.core.dependencies import RedisManager, get_current_user, get_database, get_redis
from app.schemas.common import MessageResponse
from app.schemas.domain import CommentCreateRequest, CommentResponse, CommentUpdateRequest
from app.services.task_service import TaskService

router = APIRouter(prefix="/comments", tags=["Comments"])


@router.get("/tasks/{task_id}", response_model=list[CommentResponse])
def list_comments(
    task_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> list[CommentResponse]:
    service = TaskService(db, redis_mgr)
    return [CommentResponse(**c) for c in service.list_comments(current_user, task_id)]


@router.post(
    "/tasks/{task_id}",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    task_id: str,
    payload: CommentCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> CommentResponse:
    service = TaskService(db, redis_mgr)
    return CommentResponse(**service.add_comment(current_user, task_id, payload))


@router.patch("/{comment_id}", response_model=CommentResponse)
def update_comment(
    comment_id: str,
    payload: CommentUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> CommentResponse:
    service = TaskService(db, redis_mgr)
    return CommentResponse(**service.update_comment(current_user, comment_id, payload))


@router.delete("/{comment_id}", response_model=MessageResponse)
def delete_comment(
    comment_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> MessageResponse:
    service = TaskService(db, redis_mgr)
    service.delete_comment(current_user, comment_id)
    return MessageResponse(message="Comment deleted successfully")
