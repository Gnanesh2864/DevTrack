"""Workspace and project membership management routes under /members."""

from typing import Any

from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from app.core.dependencies import RedisManager, get_current_user, get_database, get_redis
from app.schemas.common import MessageResponse
from app.schemas.domain import (
    ProjectMemberAddRequest,
    ProjectMemberResponse,
    WorkspaceMemberAddRequest,
    WorkspaceMemberResponse,
    WorkspaceMemberRoleUpdateRequest,
)
from app.services.project_service import ProjectService
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/members", tags=["Members"])


@router.get("/workspaces/{workspace_id}", response_model=list[WorkspaceMemberResponse])
def list_workspace_members(
    workspace_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> list[WorkspaceMemberResponse]:
    service = WorkspaceService(db, redis_mgr)
    return [WorkspaceMemberResponse(**m) for m in service.list_members(current_user, workspace_id)]


@router.post(
    "/workspaces/{workspace_id}",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_workspace_member(
    workspace_id: str,
    payload: WorkspaceMemberAddRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> WorkspaceMemberResponse:
    service = WorkspaceService(db, redis_mgr)
    return WorkspaceMemberResponse(**service.add_member(current_user, workspace_id, payload))


@router.patch(
    "/workspaces/{workspace_id}/{user_id}",
    response_model=WorkspaceMemberResponse,
)
def update_workspace_member_role(
    workspace_id: str,
    user_id: str,
    payload: WorkspaceMemberRoleUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> WorkspaceMemberResponse:
    service = WorkspaceService(db, redis_mgr)
    return WorkspaceMemberResponse(
        **service.update_member_role(current_user, workspace_id, user_id, payload)
    )


@router.delete("/workspaces/{workspace_id}/{user_id}", response_model=MessageResponse)
def remove_workspace_member(
    workspace_id: str,
    user_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> MessageResponse:
    service = WorkspaceService(db, redis_mgr)
    service.remove_member(current_user, workspace_id, user_id)
    return MessageResponse(message="Member removed from workspace")


@router.get("/projects/{project_id}", response_model=list[ProjectMemberResponse])
def list_project_members(
    project_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> list[ProjectMemberResponse]:
    service = ProjectService(db, redis_mgr)
    return [ProjectMemberResponse(**m) for m in service.list_members(current_user, project_id)]


@router.post(
    "/projects/{project_id}",
    response_model=ProjectMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_project_member(
    project_id: str,
    payload: ProjectMemberAddRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> ProjectMemberResponse:
    service = ProjectService(db, redis_mgr)
    return ProjectMemberResponse(**service.add_member(current_user, project_id, payload.user_id))


@router.delete("/projects/{project_id}/{user_id}", response_model=MessageResponse)
def remove_project_member(
    project_id: str,
    user_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> MessageResponse:
    service = ProjectService(db, redis_mgr)
    service.remove_member(current_user, project_id, user_id)
    return MessageResponse(message="Member removed from project")
