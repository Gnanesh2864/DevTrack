"""Workspace CRUD and summary endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from app.core.dependencies import RedisManager, get_current_user, get_database, get_redis
from app.schemas.common import MessageResponse
from app.schemas.domain import (
    WorkspaceCreateRequest,
    WorkspaceResponse,
    WorkspaceSummaryResponse,
    WorkspaceUpdateRequest,
)
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.get("", response_model=list[WorkspaceResponse])
def list_workspaces(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> list[WorkspaceResponse]:
    service = WorkspaceService(db, redis_mgr)
    return [WorkspaceResponse(**ws) for ws in service.list_for_user(current_user)]


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> WorkspaceResponse:
    service = WorkspaceService(db, redis_mgr)
    return WorkspaceResponse(**service.create(current_user, payload))


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(
    workspace_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> WorkspaceResponse:
    service = WorkspaceService(db, redis_mgr)
    return WorkspaceResponse(**service.get(current_user, workspace_id))


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
def update_workspace(
    workspace_id: str,
    payload: WorkspaceUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> WorkspaceResponse:
    service = WorkspaceService(db, redis_mgr)
    return WorkspaceResponse(**service.update(current_user, workspace_id, payload))


@router.delete("/{workspace_id}", response_model=MessageResponse)
def delete_workspace(
    workspace_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> MessageResponse:
    service = WorkspaceService(db, redis_mgr)
    service.delete(current_user, workspace_id)
    return MessageResponse(message="Workspace deleted successfully")


@router.get("/{workspace_id}/summary", response_model=WorkspaceSummaryResponse)
def get_workspace_summary(
    workspace_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> WorkspaceSummaryResponse:
    service = WorkspaceService(db, redis_mgr)
    return WorkspaceSummaryResponse(**service.get_summary(current_user, workspace_id))
