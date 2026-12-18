"""Activity feed routes."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.dependencies import RedisManager, get_current_user, get_database, get_redis
from app.schemas.common import PaginatedResponse
from app.schemas.domain import ActivityResponse
from app.services.task_service import TaskService

router = APIRouter(prefix="/activities", tags=["Activities"])


@router.get("", response_model=PaginatedResponse[ActivityResponse])
def list_activities(
    workspace_id: str | None = Query(default=None),
    project_id: str | None = Query(default=None),
    task_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> PaginatedResponse[ActivityResponse]:
    service = TaskService(db, redis_mgr)
    result = service.list_activities(
        user=current_user,
        workspace_id=workspace_id,
        project_id=project_id,
        task_id=task_id,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse[ActivityResponse](**result)
