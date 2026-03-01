import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.task import Task
from app.models.team import Team, TeamMember, TeamRole
from app.models.notification import NotificationType
from app.models.user import User
from app.schemas.team import TeamCreate, TeamMemberAdd, TeamUpdate


async def create_team(
    db: AsyncSession, data: TeamCreate, owner_id: uuid.UUID
) -> Team:
    """Create a new team. The creator becomes the owner and first member."""
    team = Team(
        name=data.name,
        description=data.description,
        owner_id=owner_id,
    )
    db.add(team)
    await db.flush()

    # Add the owner as a team member with OWNER role
    membership = TeamMember(
        user_id=owner_id,
        team_id=team.id,
        role=TeamRole.OWNER,
    )
    db.add(membership)
    await db.flush()
    await db.refresh(team)
    return team


async def get_team_by_id(db: AsyncSession, team_id: uuid.UUID) -> Team:
    """Get a team by ID with owner and members loaded, or raise 404."""
    result = await db.execute(
        select(Team)
        .options(
            selectinload(Team.owner),
            selectinload(Team.members).selectinload(TeamMember.user),
        )
        .where(Team.id == team_id)
    )
    team = result.scalar_one_or_none()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found.",
        )
    return team


async def list_user_teams(
    db: AsyncSession, user_id: uuid.UUID
) -> list[Team]:
    """List all teams the user is a member of."""
    result = await db.execute(
        select(Team)
        .join(TeamMember, TeamMember.team_id == Team.id)
        .where(TeamMember.user_id == user_id)
        .order_by(Team.created_at.desc())
    )
    return list(result.scalars().all())


async def update_team(
    db: AsyncSession,
    team_id: uuid.UUID,
    data: TeamUpdate,
    current_user_id: uuid.UUID,
) -> Team:
    """Update a team. Only owner or admin can update."""
    team = await get_team_by_id(db, team_id)
    _check_team_admin(team, current_user_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(team, field, value)

    await db.flush()
    await db.refresh(team)
    return team


async def delete_team(
    db: AsyncSession, team_id: uuid.UUID, current_user_id: uuid.UUID
) -> None:
    """Delete a team. Only the owner can delete."""
    team = await get_team_by_id(db, team_id)
    _check_team_owner(team, current_user_id)
    await db.delete(team)
    await db.flush()


async def add_team_member(
    db: AsyncSession,
    team_id: uuid.UUID,
    data: TeamMemberAdd,
    current_user_id: uuid.UUID,
) -> TeamMember:
    """Add a member to a team. Only owner or admin can add members."""
    team = await get_team_by_id(db, team_id)
    _check_team_admin(team, current_user_id)

    # Cannot add someone as OWNER role — there's only one owner
    if data.role == TeamRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add a member with the owner role.",
        )

    # Verify the target user exists
    user_result = await db.execute(
        select(User).where(User.id == data.user_id)
    )
    if not user_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    # Check if already a member
    existing = await db.execute(
        select(TeamMember).where(
            TeamMember.team_id == team_id,
            TeamMember.user_id == data.user_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this team.",
        )

    membership = TeamMember(
        user_id=data.user_id,
        team_id=team_id,
        role=data.role,
    )
    db.add(membership)
    await db.flush()
    await db.refresh(membership)

    # Load the user relationship for the response
    result = await db.execute(
        select(TeamMember)
        .options(selectinload(TeamMember.user))
        .where(TeamMember.id == membership.id)
    )
    loaded_membership = result.scalar_one()

    # Notify the added user
    if data.user_id != current_user_id:
        from app.services.notification import create_notification

        await create_notification(
            db,
            user_id=data.user_id,
            notification_type=NotificationType.TEAM_INVITE,
            title="Team Invitation",
            message=f'You have been added to team "{team.name}".',
            reference_id=team.id,
        )

    return loaded_membership


async def remove_team_member(
    db: AsyncSession,
    team_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user_id: uuid.UUID,
) -> None:
    """Remove a member from a team. Owner/admin can remove others. Members can leave."""
    team = await get_team_by_id(db, team_id)

    # Owner cannot be removed
    if user_id == team.owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove the team owner.",
        )

    # Must be the user themselves (leaving) OR an admin/owner
    if current_user_id != user_id:
        _check_team_admin(team, current_user_id)

    # Find the membership
    result = await db.execute(
        select(TeamMember).where(
            TeamMember.team_id == team_id,
            TeamMember.user_id == user_id,
        )
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User is not a member of this team.",
        )

    await db.delete(membership)
    await db.flush()


async def list_team_tasks(
    db: AsyncSession,
    team_id: uuid.UUID,
    current_user_id: uuid.UUID,
) -> list[Task]:
    """List all tasks belonging to a team. User must be a member."""
    # Verify team exists
    team = await get_team_by_id(db, team_id)
    _check_team_membership(team, current_user_id)

    result = await db.execute(
        select(Task)
        .where(Task.team_id == team_id)
        .order_by(Task.created_at.desc())
    )
    return list(result.scalars().all())


# --- Authorization helpers ---


def _get_member_role(team: Team, user_id: uuid.UUID) -> TeamRole | None:
    """Get the role of a user in a team, or None if not a member."""
    for member in team.members:
        if member.user_id == user_id:
            return member.role
    return None


def _check_team_owner(team: Team, user_id: uuid.UUID) -> None:
    """Verify the user is the team owner."""
    if team.owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the team owner can perform this action.",
        )


def _check_team_admin(team: Team, user_id: uuid.UUID) -> None:
    """Verify the user is the team owner or an admin."""
    role = _get_member_role(team, user_id)
    if role not in (TeamRole.OWNER, TeamRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only team owners and admins can perform this action.",
        )


def _check_team_membership(team: Team, user_id: uuid.UUID) -> None:
    """Verify the user is a member of the team (any role)."""
    role = _get_member_role(team, user_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be a team member to perform this action.",
        )
