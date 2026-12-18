"""Task CRUD, Kanban move, backend search/filtering/pagination, and task history routes."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from app.core.dependencies import RedisManager, get_current_user, get_database, get_redis
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.domain import (
    ActivityResponse,
    TaskCreateRequest,
    TaskMoveRequest,
    TaskResponse,
    TaskUpdateRequest,
)
from app.services.task_service import TaskService

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.get("", response_model=PaginatedResponse[TaskResponse])
def list_tasks(
    workspace_id: str | None = Query(default=None),
    project_id: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = Query(default=None),
    assignee_id: str | None = Query(default=None),
    label: str | None = Query(default=None),
    overdue: bool | None = Query(default=None),
    due_before: datetime | None = Query(default=None),
    due_after: datetime | None = Query(default=None),
    sort_by: str = Query(default="created_at", pattern=r"^(created_at|updated_at|due_date|priority|position)$"),
    sort_dir: str = Query(default="desc", pattern=r"^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> PaginatedResponse[TaskResponse]:
    service = TaskService(db, redis_mgr)
    result = service.list_tasks(
        user=current_user,
        workspace_id=workspace_id,
        project_id=project_id,
        search=search,
        status=status_filter,
        priority=priority,
        assignee_id=assignee_id,
        label=label,
        overdue=overdue,
        due_before=due_before,
        due_after=due_after,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse[TaskResponse](**result)


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> TaskResponse:
    service = TaskService(db, redis_mgr)
    return TaskResponse(**service.create(current_user, payload))


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> TaskResponse:
    service = TaskService(db, redis_mgr)
    return TaskResponse(**service.get(current_user, task_id))


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: str,
    payload: TaskUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> TaskResponse:
    service = TaskService(db, redis_mgr)
    return TaskResponse(**service.update(current_user, task_id, payload))


@router.patch("/{task_id}/move", response_model=TaskResponse)
def move_task(
    task_id: str,
    payload: TaskMoveRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> TaskResponse:
    service = TaskService(db, redis_mgr)
    return TaskResponse(**service.move(current_user, task_id, payload))


@router.delete("/{task_id}", response_model=MessageResponse)
def delete_task(
    task_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> MessageResponse:
    service = TaskService(db, redis_mgr)
    service.delete(current_user, task_id)
    return MessageResponse(message="Task deleted successfully")


@router.get("/{task_id}/history", response_model=PaginatedResponse[ActivityResponse])
def get_task_history(
    task_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> PaginatedResponse[ActivityResponse]:
    service = TaskService(db, redis_mgr)
    result = service.list_activities(current_user, task_id=task_id, page=page, page_size=page_size)
    return PaginatedResponse[ActivityResponse](**result)
