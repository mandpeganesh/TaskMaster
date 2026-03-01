import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.task import TaskPriority, TaskStatus
from app.schemas.user import UserPublic


# --- Request Schemas ---


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    status: TaskStatus = TaskStatus.OPEN
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: datetime | None = None
    assignee_id: uuid.UUID | None = None
    team_id: uuid.UUID | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    priority: TaskPriority | None = None
    due_date: datetime | None = None
    team_id: uuid.UUID | None = None


class TaskAssign(BaseModel):
    assignee_id: uuid.UUID | None = None


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


# --- Query Params ---


class TaskFilter(BaseModel):
    """Query parameters for filtering/sorting/searching tasks."""
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assignee_id: uuid.UUID | None = None
    team_id: uuid.UUID | None = None
    search: str | None = Field(None, max_length=255)
    sort_by: str = Field("created_at", pattern=r"^(created_at|updated_at|due_date|title|priority|status)$")
    sort_order: str = Field("desc", pattern=r"^(asc|desc)$")
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


# --- Response Schemas ---


class TaskResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: datetime | None
    creator_id: uuid.UUID
    assignee_id: uuid.UUID | None
    team_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TaskDetailResponse(TaskResponse):
    """Task with expanded creator and assignee info."""
    creator: UserPublic | None = None
    assignee: UserPublic | None = None

    model_config = {"from_attributes": True}


class TaskListResponse(BaseModel):
    items: list[TaskResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
