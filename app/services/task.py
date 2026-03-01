import math
import uuid

from fastapi import HTTPException, status
from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.task import Task, TaskPriority, TaskStatus
from app.models.user import User
from app.models.notification import NotificationType
from app.schemas.task import (
    TaskAssign,
    TaskCreate,
    TaskFilter,
    TaskListResponse,
    TaskStatusUpdate,
    TaskUpdate,
)


async def create_task(
    db: AsyncSession, data: TaskCreate, creator_id: uuid.UUID
) -> Task:
    """Create a new task."""
    # Validate assignee exists if provided
    if data.assignee_id:
        assignee = await db.execute(
            select(User).where(User.id == data.assignee_id)
        )
        if not assignee.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assignee user not found.",
            )

    task = Task(
        title=data.title,
        description=data.description,
        status=data.status,
        priority=data.priority,
        due_date=data.due_date,
        creator_id=creator_id,
        assignee_id=data.assignee_id,
        team_id=data.team_id,
    )
    db.add(task)
    await db.flush()
    await db.refresh(task)
    return task


async def get_task_by_id(db: AsyncSession, task_id: uuid.UUID) -> Task:
    """Get a task by ID or raise 404."""
    result = await db.execute(
        select(Task)
        .options(selectinload(Task.creator), selectinload(Task.assignee))
        .where(Task.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )
    return task


def _apply_filters(query: Select, filters: TaskFilter) -> Select:
    """Apply filtering conditions to a task query."""
    if filters.status:
        query = query.where(Task.status == filters.status)
    if filters.priority:
        query = query.where(Task.priority == filters.priority)
    if filters.assignee_id:
        query = query.where(Task.assignee_id == filters.assignee_id)
    if filters.team_id:
        query = query.where(Task.team_id == filters.team_id)
    if filters.search:
        search_term = f"%{filters.search}%"
        query = query.where(
            or_(
                Task.title.ilike(search_term),
                Task.description.ilike(search_term),
            )
        )
    return query


def _apply_sorting(query: Select, filters: TaskFilter) -> Select:
    """Apply sorting to a task query."""
    sort_columns = {
        "created_at": Task.created_at,
        "updated_at": Task.updated_at,
        "due_date": Task.due_date,
        "title": Task.title,
        "priority": Task.priority,
        "status": Task.status,
    }
    sort_col = sort_columns.get(filters.sort_by, Task.created_at)
    if filters.sort_order == "asc":
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())
    return query


async def list_tasks(
    db: AsyncSession, filters: TaskFilter, user_id: uuid.UUID | None = None
) -> TaskListResponse:
    """List tasks with filtering, sorting, searching, and pagination.

    If user_id is provided, only returns tasks where the user is creator or assignee.
    """
    # Base query
    query = select(Task)

    # Scope to user's tasks if user_id is provided
    if user_id:
        query = query.where(
            or_(Task.creator_id == user_id, Task.assignee_id == user_id)
        )

    # Apply filters
    query = _apply_filters(query, filters)

    # Count total before pagination
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    # Apply sorting and pagination
    query = _apply_sorting(query, filters)
    offset = (filters.page - 1) * filters.page_size
    query = query.offset(offset).limit(filters.page_size)

    result = await db.execute(query)
    tasks = list(result.scalars().all())

    total_pages = math.ceil(total / filters.page_size) if total > 0 else 1

    return TaskListResponse(
        items=tasks,
        total=total,
        page=filters.page,
        page_size=filters.page_size,
        total_pages=total_pages,
    )


async def update_task(
    db: AsyncSession,
    task_id: uuid.UUID,
    data: TaskUpdate,
    current_user_id: uuid.UUID,
) -> Task:
    """Update a task. Only the creator can update it."""
    task = await get_task_by_id(db, task_id)
    _check_task_owner(task, current_user_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(task, field, value)

    await db.flush()
    await db.refresh(task)
    return task


async def delete_task(
    db: AsyncSession, task_id: uuid.UUID, current_user_id: uuid.UUID
) -> None:
    """Delete a task. Only the creator can delete it."""
    task = await get_task_by_id(db, task_id)
    _check_task_owner(task, current_user_id)
    await db.delete(task)
    await db.flush()


async def assign_task(
    db: AsyncSession,
    task_id: uuid.UUID,
    data: TaskAssign,
    current_user_id: uuid.UUID,
) -> Task:
    """Assign or unassign a task. Only the creator can assign."""
    task = await get_task_by_id(db, task_id)
    _check_task_owner(task, current_user_id)

    # Validate assignee exists if provided
    if data.assignee_id:
        assignee = await db.execute(
            select(User).where(User.id == data.assignee_id)
        )
        if not assignee.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assignee user not found.",
            )

    task.assignee_id = data.assignee_id
    await db.flush()
    await db.refresh(task)

    # Notify the assignee
    if data.assignee_id and data.assignee_id != current_user_id:
        from app.services.notification import create_notification

        await create_notification(
            db,
            user_id=data.assignee_id,
            notification_type=NotificationType.TASK_ASSIGNED,
            title="Task Assigned",
            message=f'You have been assigned to task "{task.title}".',
            reference_id=task.id,
        )

    return task


async def update_task_status(
    db: AsyncSession,
    task_id: uuid.UUID,
    data: TaskStatusUpdate,
    current_user_id: uuid.UUID,
) -> Task:
    """Update task status. Creator or assignee can update status."""
    task = await get_task_by_id(db, task_id)
    _check_task_participant(task, current_user_id)

    task.status = data.status
    await db.flush()
    await db.refresh(task)

    # Notify the other participant (creator or assignee)
    from app.services.notification import create_notification

    notify_user_id = None
    if current_user_id == task.creator_id and task.assignee_id:
        notify_user_id = task.assignee_id
    elif current_user_id == task.assignee_id:
        notify_user_id = task.creator_id

    if notify_user_id:
        await create_notification(
            db,
            user_id=notify_user_id,
            notification_type=NotificationType.TASK_UPDATED
            if data.status != TaskStatus.COMPLETED
            else NotificationType.TASK_COMPLETED,
            title="Task Status Updated",
            message=f'Task "{task.title}" status changed to {data.status.value}.',
            reference_id=task.id,
        )

    return task


def _check_task_owner(task: Task, user_id: uuid.UUID) -> None:
    """Verify the user is the task creator."""
    if task.creator_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the task creator can perform this action.",
        )


def _check_task_participant(task: Task, user_id: uuid.UUID) -> None:
    """Verify the user is either the task creator or assignee."""
    if task.creator_id != user_id and task.assignee_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the task creator or assignee can perform this action.",
        )
