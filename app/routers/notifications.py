import uuid

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status

from app.dependencies import CurrentUser, DBSession
from app.schemas.notification import NotificationListResponse, NotificationResponse
from app.schemas.user import MessageResponse
from app.services.notification import (
    list_notifications,
    mark_all_read,
    mark_notification_read,
)
from app.utils.security import decode_token
from app.utils.websocket_manager import manager

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


@router.get(
    "/",
    response_model=NotificationListResponse,
    summary="List your notifications",
)
async def get_notifications(
    current_user: CurrentUser,
    db: DBSession,
):
    """List all notifications for the current user, newest first."""
    return await list_notifications(db, current_user.id)


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark a notification as read",
)
async def read_notification(
    notification_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Mark a single notification as read."""
    return await mark_notification_read(db, notification_id, current_user.id)


@router.post(
    "/read-all",
    response_model=MessageResponse,
    summary="Mark all notifications as read",
)
async def read_all_notifications(
    current_user: CurrentUser,
    db: DBSession,
):
    """Mark all unread notifications as read."""
    count = await mark_all_read(db, current_user.id)
    return MessageResponse(message=f"Marked {count} notifications as read.")


@router.websocket("/ws")
async def websocket_notifications(websocket: WebSocket):
    """WebSocket endpoint for real-time notifications.

    Connect with: ws://host/api/v1/notifications/ws?token=<access_token>

    The server will push notification events as JSON messages.
    """
    # Authenticate via query parameter token
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Missing authentication token")
        return

    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        await websocket.close(code=4001, reason="Invalid or expired token")
        return

    user_id_str = payload.get("sub")
    if not user_id_str:
        await websocket.close(code=4001, reason="Invalid token payload")
        return

    try:
        user_id = uuid.UUID(user_id_str)
    except ValueError:
        await websocket.close(code=4001, reason="Invalid user ID in token")
        return

    # Connect
    await manager.connect(websocket, user_id)
    try:
        # Keep the connection alive — wait for client messages (ping/pong, etc.)
        while True:
            # We don't expect meaningful messages from the client,
            # but we need to await to detect disconnection
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, user_id)
