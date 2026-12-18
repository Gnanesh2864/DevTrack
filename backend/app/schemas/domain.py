"""Pydantic schemas for workspaces, projects, members, tasks, comments, activities, and dashboard."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.enums import (
    ActivityAction,
    ProjectStatus,
    TaskPriority,
    TaskStatus,
    WorkspaceRole,
)
from app.schemas.auth import UserSummary


# ---------------- Workspaces ----------------


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=500)


class WorkspaceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=500)


class WorkspaceMemberAddRequest(BaseModel):
    email: EmailStr
    role: WorkspaceRole = WorkspaceRole.MEMBER

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class WorkspaceMemberRoleUpdateRequest(BaseModel):
    role: WorkspaceRole


class WorkspaceMemberResponse(BaseModel):
    id: str
    workspace_id: str
    user: UserSummary
    role: WorkspaceRole
    joined_at: datetime


class WorkspaceResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: str
    owner_id: str
    current_user_role: WorkspaceRole
    member_count: int = 0
    project_count: int = 0
    created_at: datetime
    updated_at: datetime


class WorkspaceSummaryResponse(BaseModel):
    workspace_id: str
    name: str
    member_count: int
    project_count: int
    active_project_count: int
    task_count: int
    completed_task_count: int
    overdue_task_count: int
    completion_rate: float


# ---------------- Projects ----------------


class ProjectCreateRequest(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=100)
    key: str | None = Field(default=None, min_length=2, max_length=8, pattern=r"^[A-Za-z0-9]+$")
    description: str = Field(default="", max_length=1000)
    status: ProjectStatus = ProjectStatus.ACTIVE
    start_date: datetime | None = None
    due_date: datetime | None = None


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    status: ProjectStatus | None = None
    start_date: datetime | None = None
    due_date: datetime | None = None


class ProjectMemberAddRequest(BaseModel):
    user_id: str


class ProjectMemberResponse(BaseModel):
    id: str
    project_id: str
    user: UserSummary
    added_at: datetime


class ProjectResponse(BaseModel):
    id: str
    workspace_id: str
    name: str
    key: str
    description: str
    status: ProjectStatus
    start_date: datetime | None = None
    due_date: datetime | None = None
    owner_id: str
    task_count: int = 0
    completed_task_count: int = 0
    progress_percent: float = 0.0
    member_count: int = 0
    created_at: datetime
    updated_at: datetime


# ---------------- Tasks ----------------


class TaskCreateRequest(BaseModel):
    project_id: str
    title: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=5000)
    assignee_id: str | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.TODO
    labels: list[str] = Field(default_factory=list, max_length=10)
    due_date: datetime | None = None

    @field_validator("labels")
    @classmethod
    def clean_labels(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in values:
            tag = item.strip().lower()[:30]
            if tag and tag not in seen:
                seen.add(tag)
                cleaned.append(tag)
        return cleaned


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    assignee_id: str | None = None
    clear_assignee: bool = False
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    labels: list[str] | None = Field(default=None, max_length=10)
    due_date: datetime | None = None
    clear_due_date: bool = False

    @field_validator("labels")
    @classmethod
    def clean_labels(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in values:
            tag = item.strip().lower()[:30]
            if tag and tag not in seen:
                seen.add(tag)
                cleaned.append(tag)
        return cleaned


class TaskMoveRequest(BaseModel):
    status: TaskStatus
    position: int = Field(default=0, ge=0, le=100000)


class TaskResponse(BaseModel):
    id: str
    identifier: str
    workspace_id: str
    project_id: str
    project_name: str | None = None
    project_key: str | None = None
    title: str
    description: str
    assignee: UserSummary | None = None
    reporter: UserSummary | None = None
    priority: TaskPriority
    status: TaskStatus
    labels: list[str] = Field(default_factory=list)
    due_date: datetime | None = None
    is_overdue: bool = False
    position: int = 0
    comment_count: int = 0
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# ---------------- Comments ----------------


class CommentCreateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=3000)


class CommentUpdateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=3000)


class CommentResponse(BaseModel):
    id: str
    task_id: str
    author: UserSummary
    content: str
    is_edited: bool = False
    created_at: datetime
    updated_at: datetime


# ---------------- Activities ----------------


class ActivityResponse(BaseModel):
    id: str
    workspace_id: str
    project_id: str | None = None
    task_id: str | None = None
    task_identifier: str | None = None
    actor: UserSummary | None = None
    action: ActivityAction
    message: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


# ---------------- Dashboard ----------------


class ChartSlice(BaseModel):
    name: str
    key: str
    value: int


class ProjectProgressItem(BaseModel):
    id: str
    name: str
    key: str
    status: ProjectStatus
    total_tasks: int
    completed_tasks: int
    progress_percent: float


class CompletionTrendPoint(BaseModel):
    date: str
    created: int
    completed: int


class DashboardOverviewResponse(BaseModel):
    workspace_id: str
    total_projects: int
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    in_progress_tasks: int
    overdue_tasks: int
    assigned_to_me: int
    status_distribution: list[ChartSlice]
    priority_distribution: list[ChartSlice]
    project_progress: list[ProjectProgressItem]
    completion_trend: list[CompletionTrendPoint]
    upcoming_deadlines: list[TaskResponse]
    recent_activity: list[ActivityResponse]
    cache_hit: bool = False
