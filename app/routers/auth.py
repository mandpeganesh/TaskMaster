from fastapi import APIRouter, status

from app.dependencies import CurrentUser, DBSession
from app.schemas.user import (
    MessageResponse,
    TokenRefresh,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.services.auth import (
    authenticate_user,
    create_tokens,
    refresh_access_token,
    register_user,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(data: UserRegister, db: DBSession):
    """Create a new user account with email, username, and password."""
    user = await register_user(db, data)
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and get tokens",
)
async def login(data: UserLogin, db: DBSession):
    """Authenticate with email and password. Returns access and refresh tokens."""
    user = await authenticate_user(db, data.email, data.password)
    return create_tokens(str(user.id))


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
)
async def refresh(data: TokenRefresh, db: DBSession):
    """Exchange a valid refresh token for a new token pair."""
    return await refresh_access_token(db, data.refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout (client-side token discard)",
)
async def logout(current_user: CurrentUser):
    """Logout the current user.

    Note: Since we use stateless JWTs, the client should discard the tokens.
    For a more robust solution, a token blacklist could be implemented with Redis.
    """
    return MessageResponse(message="Successfully logged out.")
