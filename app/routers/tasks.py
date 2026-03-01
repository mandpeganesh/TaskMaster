import uuid

from fastapi import APIRouter, Query, status

from app.dependencies import CurrentUser, DBSession
from app.models.task import TaskPriority, TaskStatus
from app.schemas.task import (
    TaskAssign,
    TaskCreate,
    TaskDetailResponse,
    TaskFilter,
    TaskListResponse,
    TaskResponse,
    TaskStatusUpdate,
    TaskUpdate,
)
from app.schemas.user import MessageResponse
from app.services.task import (
    assign_task,
    create_task,
    delete_task,
    get_task_by_id,
    list_tasks,
    update_task,
    update_task_status,
)

router = APIRouter(prefix="/api/v1/tasks", tags=["Tasks"])


@router.post(
    "/",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task",
)
async def create_new_task(
    data: TaskCreate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Create a new task. The authenticated user becomes the task creator."""
    task = await create_task(db, data, current_user.id)
    return task


@router.get(
    "/",
    response_model=TaskListResponse,
    summary="List tasks with filters",
)
async def get_tasks(
    current_user: CurrentUser,
    db: DBSession,
    task_status: TaskStatus | None = Query(None, alias="status"),
    priority: TaskPriority | None = None,
    assignee_id: uuid.UUID | None = None,
    team_id: uuid.UUID | None = None,
    search: str | None = Query(None, max_length=255),
    sort_by: str = Query("created_at", pattern=r"^(created_at|updated_at|due_date|title|priority|status)$"),
    sort_order: str = Query("desc", pattern=r"^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    my_tasks: bool = Query(False, description="If true, only show tasks where you are creator or assignee"),
):
    """List tasks with optional filtering, sorting, searching, and pagination.

    Use `my_tasks=true` to only see tasks you created or are assigned to.
    """
    filters = TaskFilter(
        status=task_status,
        priority=priority,
        assignee_id=assignee_id,
        team_id=team_id,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    user_id = current_user.id if my_tasks else None
    return await list_tasks(db, filters, user_id=user_id)


@router.get(
    "/{task_id}",
    response_model=TaskDetailResponse,
    summary="Get task details",
)
async def get_task(
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Get a task's full details including creator and assignee info."""
    return await get_task_by_id(db, task_id)


@router.put(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update a task",
)
async def update_existing_task(
    task_id: uuid.UUID,
    data: TaskUpdate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Update a task. Only the task creator can update it."""
    return await update_task(db, task_id, data, current_user.id)


@router.delete(
    "/{task_id}",
    response_model=MessageResponse,
    summary="Delete a task",
)
async def delete_existing_task(
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Delete a task. Only the task creator can delete it."""
    await delete_task(db, task_id, current_user.id)
    return MessageResponse(message="Task deleted successfully.")


@router.patch(
    "/{task_id}/assign",
    response_model=TaskResponse,
    summary="Assign task to a user",
)
async def assign_task_to_user(
    task_id: uuid.UUID,
    data: TaskAssign,
    current_user: CurrentUser,
    db: DBSession,
):
    """Assign or unassign a task. Only the task creator can assign.

    Set `assignee_id` to `null` to unassign.
    """
    return await assign_task(db, task_id, data, current_user.id)


@router.patch(
    "/{task_id}/status",
    response_model=TaskResponse,
    summary="Update task status",
)
async def change_task_status(
    task_id: uuid.UUID,
    data: TaskStatusUpdate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Update the status of a task. Both creator and assignee can update status."""
    return await update_task_status(db, task_id, data, current_user.id)
