import uuid

from fastapi import APIRouter, status

from app.dependencies import CurrentUser, DBSession
from app.schemas.user import (
    MessageResponse,
    PasswordChange,
    UserPublic,
    UserResponse,
    UserUpdate,
)
from app.services.user import change_password, get_user_public, update_user_profile

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def get_me(current_user: CurrentUser):
    """Return the authenticated user's full profile."""
    return current_user


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update current user profile",
)
async def update_me(
    data: UserUpdate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Update the authenticated user's profile (username, full_name)."""
    return await update_user_profile(db, current_user, data)


@router.put(
    "/me/password",
    response_model=MessageResponse,
    summary="Change password",
)
async def update_password(
    data: PasswordChange,
    current_user: CurrentUser,
    db: DBSession,
):
    """Change the authenticated user's password."""
    await change_password(db, current_user, data)
    return MessageResponse(message="Password updated successfully.")


@router.get(
    "/{user_id}",
    response_model=UserPublic,
    summary="Get user public profile",
)
async def get_user(user_id: uuid.UUID, db: DBSession):
    """Get a user's public profile by their ID."""
    return await get_user_public(db, user_id)
