import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification, NotificationType
from app.schemas.notification import NotificationListResponse
from app.utils.websocket_manager import manager


async def create_notification(
    db: AsyncSession,
    user_id: uuid.UUID,
    notification_type: NotificationType,
    title: str,
    message: str,
    reference_id: uuid.UUID | None = None,
) -> Notification:
    """Create a notification and push it via WebSocket if the user is connected."""
    notification = Notification(
        user_id=user_id,
        type=notification_type,
        title=title,
        message=message,
        reference_id=reference_id,
    )
    db.add(notification)
    await db.flush()
    await db.refresh(notification)

    # Push via WebSocket if user is connected
    await manager.send_to_user(user_id, {
        "type": "notification",
        "data": {
            "id": str(notification.id),
            "notification_type": notification.type.value,
            "title": notification.title,
            "message": notification.message,
            "reference_id": str(notification.reference_id) if notification.reference_id else None,
            "created_at": notification.created_at.isoformat(),
        },
    })

    return notification


async def list_notifications(
    db: AsyncSession, user_id: uuid.UUID
) -> NotificationListResponse:
    """List all notifications for a user, newest first."""
    result = await db.execute(
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
    )
    notifications = list(result.scalars().all())

    # Count unread
    unread_result = await db.execute(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user_id, Notification.is_read == False)  # noqa: E712
    )
    unread_count = unread_result.scalar_one()

    return NotificationListResponse(
        items=notifications,
        total=len(notifications),
        unread_count=unread_count,
    )


async def mark_notification_read(
    db: AsyncSession, notification_id: uuid.UUID, user_id: uuid.UUID
) -> Notification:
    """Mark a single notification as read."""
    result = await db.execute(
        select(Notification).where(Notification.id == notification_id)
    )
    notification = result.scalar_one_or_none()
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    if notification.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This notification does not belong to you.",
        )

    notification.is_read = True
    await db.flush()
    await db.refresh(notification)
    return notification


async def mark_all_read(db: AsyncSession, user_id: uuid.UUID) -> int:
    """Mark all notifications for a user as read. Returns the count updated."""
    result = await db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read == False)  # noqa: E712
        .values(is_read=True)
    )
    await db.flush()
    return result.rowcount
