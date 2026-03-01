import os
import uuid

import aiofiles

from app.config import settings


def get_upload_path(filename: str) -> tuple[str, str]:
    """Generate a unique filepath for an upload. Returns (unique_filename, full_path)."""
    ext = os.path.splitext(filename)[1]
    unique_name = f"{uuid.uuid4().hex}{ext}"
    full_path = os.path.join(settings.upload_dir, unique_name)
    return unique_name, full_path


async def save_upload(file_content: bytes, filepath: str) -> None:
    """Save uploaded file content to disk."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    async with aiofiles.open(filepath, "wb") as f:
        await f.write(file_content)


async def delete_upload(filepath: str) -> None:
    """Delete an uploaded file from disk."""
    if os.path.exists(filepath):
        os.remove(filepath)


ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
    "application/pdf",
    "text/plain",
    "text/csv",
    "application/json",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/zip",
}


def validate_file(content_type: str, size: int) -> str | None:
    """Validate file content type and size. Returns error message or None if valid."""
    max_size = settings.max_upload_size_mb * 1024 * 1024
    if content_type not in ALLOWED_CONTENT_TYPES:
        return f"File type '{content_type}' is not allowed."
    if size > max_size:
        return f"File size exceeds the maximum allowed size of {settings.max_upload_size_mb}MB."
    return None
