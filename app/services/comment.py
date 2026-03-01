import os
import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.comment import Attachment, Comment
from app.models.task import Task
from app.models.notification import NotificationType
from app.schemas.comment import CommentCreate, CommentUpdate
from app.utils.file_handler import delete_upload, get_upload_path, save_upload, validate_file


# --- Comment Service ---


async def create_comment(
    db: AsyncSession,
    task_id: uuid.UUID,
    data: CommentCreate,
    user_id: uuid.UUID,
) -> Comment:
    """Add a comment to a task."""
    # Verify the task exists
    task = await _get_task_or_404(db, task_id)

    comment = Comment(
        content=data.content,
        task_id=task_id,
        user_id=user_id,
    )
    db.add(comment)
    await db.flush()
    await db.refresh(comment)

    # Notify task creator and assignee (excluding the comment author)
    from app.services.notification import create_notification

    notify_users = set()
    if task.creator_id != user_id:
        notify_users.add(task.creator_id)
    if task.assignee_id and task.assignee_id != user_id:
        notify_users.add(task.assignee_id)

    for notify_uid in notify_users:
        await create_notification(
            db,
            user_id=notify_uid,
            notification_type=NotificationType.COMMENT_ADDED,
            title="New Comment",
            message=f'A new comment was added to task "{task.title}".',
            reference_id=task.id,
        )

    # Reload with user relationship
    result = await db.execute(
        select(Comment)
        .options(selectinload(Comment.user))
        .where(Comment.id == comment.id)
    )
    return result.scalar_one()


async def list_comments(
    db: AsyncSession, task_id: uuid.UUID
) -> list[Comment]:
    """List all comments on a task."""
    await _get_task_or_404(db, task_id)

    result = await db.execute(
        select(Comment)
        .options(selectinload(Comment.user))
        .where(Comment.task_id == task_id)
        .order_by(Comment.created_at.asc())
    )
    return list(result.scalars().all())


async def update_comment(
    db: AsyncSession,
    comment_id: uuid.UUID,
    data: CommentUpdate,
    current_user_id: uuid.UUID,
) -> Comment:
    """Update a comment. Only the comment author can edit."""
    comment = await _get_comment_or_404(db, comment_id)

    if comment.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the comment author can edit this comment.",
        )

    comment.content = data.content
    await db.flush()
    await db.refresh(comment)

    # Reload with user
    result = await db.execute(
        select(Comment)
        .options(selectinload(Comment.user))
        .where(Comment.id == comment.id)
    )
    return result.scalar_one()


async def delete_comment(
    db: AsyncSession,
    comment_id: uuid.UUID,
    current_user_id: uuid.UUID,
) -> None:
    """Delete a comment. Only the comment author can delete."""
    comment = await _get_comment_or_404(db, comment_id)

    if comment.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the comment author can delete this comment.",
        )

    await db.delete(comment)
    await db.flush()


# --- Attachment Service ---


async def upload_attachment(
    db: AsyncSession,
    task_id: uuid.UUID,
    file: UploadFile,
    user_id: uuid.UUID,
) -> Attachment:
    """Upload a file attachment to a task."""
    await _get_task_or_404(db, task_id)

    # Read file content
    file_content = await file.read()
    file_size = len(file_content)
    content_type = file.content_type or "application/octet-stream"
    original_filename = file.filename or "unnamed"

    # Validate file
    error = validate_file(content_type, file_size)
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error,
        )

    # Save file to disk
    stored_filename, filepath = get_upload_path(original_filename)
    await save_upload(file_content, filepath)

    # Create DB record
    attachment = Attachment(
        filename=original_filename,
        stored_filename=stored_filename,
        content_type=content_type,
        file_size=file_size,
        task_id=task_id,
        uploaded_by=user_id,
    )
    db.add(attachment)
    await db.flush()
    await db.refresh(attachment)
    return attachment


async def list_attachments(
    db: AsyncSession, task_id: uuid.UUID
) -> list[Attachment]:
    """List all attachments on a task."""
    await _get_task_or_404(db, task_id)

    result = await db.execute(
        select(Attachment)
        .where(Attachment.task_id == task_id)
        .order_by(Attachment.created_at.asc())
    )
    return list(result.scalars().all())


async def get_attachment_by_id(
    db: AsyncSession, attachment_id: uuid.UUID
) -> Attachment:
    """Get an attachment by ID or raise 404."""
    result = await db.execute(
        select(Attachment).where(Attachment.id == attachment_id)
    )
    attachment = result.scalar_one_or_none()
    if not attachment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )
    return attachment


async def delete_attachment(
    db: AsyncSession,
    attachment_id: uuid.UUID,
    current_user_id: uuid.UUID,
) -> None:
    """Delete an attachment. Only the uploader can delete."""
    attachment = await get_attachment_by_id(db, attachment_id)

    if attachment.uploaded_by != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the uploader can delete this attachment.",
        )

    # Delete file from disk
    from app.config import settings

    filepath = os.path.join(settings.upload_dir, attachment.stored_filename)
    await delete_upload(filepath)

    await db.delete(attachment)
    await db.flush()


# --- Helpers ---


async def _get_task_or_404(db: AsyncSession, task_id: uuid.UUID) -> Task:
    """Get a task by ID or raise 404."""
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )
    return task


async def _get_comment_or_404(db: AsyncSession, comment_id: uuid.UUID) -> Comment:
    """Get a comment by ID or raise 404."""
    result = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = result.scalar_one_or_none()
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found.",
        )
    return comment
