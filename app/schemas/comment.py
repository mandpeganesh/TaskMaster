import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.user import UserPublic


# --- Comment Schemas ---


class CommentCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)


class CommentUpdate(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)


class CommentResponse(BaseModel):
    id: uuid.UUID
    content: str
    task_id: uuid.UUID
    user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    user: UserPublic | None = None

    model_config = {"from_attributes": True}


# --- Attachment Schemas ---


class AttachmentResponse(BaseModel):
    id: uuid.UUID
    filename: str
    stored_filename: str
    content_type: str
    file_size: int
    task_id: uuid.UUID
    uploaded_by: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
