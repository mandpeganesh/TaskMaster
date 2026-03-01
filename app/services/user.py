import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.schemas.user import PasswordChange, UserUpdate
from app.utils.security import hash_password, verify_password


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_public(db: AsyncSession, user_id: uuid.UUID) -> User:
    """Get user by ID or raise 404."""
    user = await get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    return user


async def update_user_profile(
    db: AsyncSession, user: User, data: UserUpdate
) -> User:
    """Update user profile fields. Raises HTTPException on conflicts."""
    if data.username and data.username != user.username:
        # Check uniqueness
        existing = await db.execute(
            select(User).where(User.username == data.username)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this username already exists.",
            )
        user.username = data.username

    if data.full_name is not None:
        user.full_name = data.full_name

    await db.flush()
    await db.refresh(user)
    return user


async def change_password(
    db: AsyncSession, user: User, data: PasswordChange
) -> None:
    """Change user password. Validates current password first."""
    if not verify_password(data.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    user.hashed_password = hash_password(data.new_password)
    await db.flush()
