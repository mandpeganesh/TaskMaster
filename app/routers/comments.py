import os
import uuid

from fastapi import APIRouter, UploadFile, status
from fastapi.responses import FileResponse

from app.config import settings
from app.dependencies import CurrentUser, DBSession
from app.schemas.comment import AttachmentResponse, CommentCreate, CommentResponse, CommentUpdate
from app.schemas.user import MessageResponse
from app.services.comment import (
    create_comment,
    delete_attachment,
    delete_comment,
    get_attachment_by_id,
    list_attachments,
    list_comments,
    update_comment,
    upload_attachment,
)

router = APIRouter(prefix="/api/v1/tasks", tags=["Comments & Attachments"])


# --- Comment Endpoints ---


@router.post(
    "/{task_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a comment to a task",
)
async def add_comment(
    task_id: uuid.UUID,
    data: CommentCreate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Add a comment to a task."""
    return await create_comment(db, task_id, data, current_user.id)


@router.get(
    "/{task_id}/comments",
    response_model=list[CommentResponse],
    summary="List comments on a task",
)
async def get_comments(
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """List all comments on a task, ordered by creation time."""
    return await list_comments(db, task_id)


@router.put(
    "/comments/{comment_id}",
    response_model=CommentResponse,
    summary="Update a comment",
)
async def update_existing_comment(
    comment_id: uuid.UUID,
    data: CommentUpdate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Update a comment. Only the comment author can edit."""
    return await update_comment(db, comment_id, data, current_user.id)


@router.delete(
    "/comments/{comment_id}",
    response_model=MessageResponse,
    summary="Delete a comment",
)
async def delete_existing_comment(
    comment_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Delete a comment. Only the comment author can delete."""
    await delete_comment(db, comment_id, current_user.id)
    return MessageResponse(message="Comment deleted successfully.")


# --- Attachment Endpoints ---


@router.post(
    "/{task_id}/attachments",
    response_model=AttachmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload an attachment to a task",
)
async def upload_file(
    task_id: uuid.UUID,
    file: UploadFile,
    current_user: CurrentUser,
    db: DBSession,
):
    """Upload a file attachment to a task."""
    return await upload_attachment(db, task_id, file, current_user.id)


@router.get(
    "/{task_id}/attachments",
    response_model=list[AttachmentResponse],
    summary="List attachments on a task",
)
async def get_attachments(
    task_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """List all attachments on a task."""
    return await list_attachments(db, task_id)


@router.get(
    "/attachments/{attachment_id}/download",
    summary="Download an attachment",
)
async def download_attachment(
    attachment_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Download an attachment file."""
    attachment = await get_attachment_by_id(db, attachment_id)
    filepath = os.path.join(settings.upload_dir, attachment.stored_filename)

    if not os.path.exists(filepath):
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="File not found on disk.")

    return FileResponse(
        path=filepath,
        filename=attachment.filename,
        media_type=attachment.content_type,
    )


@router.delete(
    "/attachments/{attachment_id}",
    response_model=MessageResponse,
    summary="Delete an attachment",
)
async def delete_existing_attachment(
    attachment_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Delete an attachment. Only the uploader can delete."""
    await delete_attachment(db, attachment_id, current_user.id)
    return MessageResponse(message="Attachment deleted successfully.")
