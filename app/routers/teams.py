import uuid

from fastapi import APIRouter, status

from app.dependencies import CurrentUser, DBSession
from app.schemas.task import TaskResponse
from app.schemas.team import (
    TeamCreate,
    TeamDetailResponse,
    TeamListResponse,
    TeamMemberAdd,
    TeamMemberResponse,
    TeamResponse,
    TeamUpdate,
)
from app.schemas.user import MessageResponse
from app.services.team import (
    add_team_member,
    create_team,
    delete_team,
    get_team_by_id,
    list_team_tasks,
    list_user_teams,
    remove_team_member,
    update_team,
)

router = APIRouter(prefix="/api/v1/teams", tags=["Teams"])


@router.post(
    "/",
    response_model=TeamResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new team",
)
async def create_new_team(
    data: TeamCreate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Create a new team. The authenticated user becomes the team owner."""
    team = await create_team(db, data, current_user.id)
    return team


@router.get(
    "/",
    response_model=TeamListResponse,
    summary="List your teams",
)
async def get_my_teams(
    current_user: CurrentUser,
    db: DBSession,
):
    """List all teams the current user is a member of."""
    teams = await list_user_teams(db, current_user.id)
    return TeamListResponse(items=teams, total=len(teams))


@router.get(
    "/{team_id}",
    response_model=TeamDetailResponse,
    summary="Get team details",
)
async def get_team(
    team_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Get a team's full details including owner and members."""
    return await get_team_by_id(db, team_id)


@router.put(
    "/{team_id}",
    response_model=TeamResponse,
    summary="Update a team",
)
async def update_existing_team(
    team_id: uuid.UUID,
    data: TeamUpdate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Update a team's name or description. Only owner or admin."""
    return await update_team(db, team_id, data, current_user.id)


@router.delete(
    "/{team_id}",
    response_model=MessageResponse,
    summary="Delete a team",
)
async def delete_existing_team(
    team_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Delete a team. Only the team owner can delete."""
    await delete_team(db, team_id, current_user.id)
    return MessageResponse(message="Team deleted successfully.")


@router.post(
    "/{team_id}/members",
    response_model=TeamMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a member to a team",
)
async def add_member(
    team_id: uuid.UUID,
    data: TeamMemberAdd,
    current_user: CurrentUser,
    db: DBSession,
):
    """Add a user to the team. Only owner or admin can add members."""
    return await add_team_member(db, team_id, data, current_user.id)


@router.delete(
    "/{team_id}/members/{user_id}",
    response_model=MessageResponse,
    summary="Remove a member from a team",
)
async def remove_member(
    team_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Remove a user from the team. Owner/admin can remove others. Members can leave."""
    await remove_team_member(db, team_id, user_id, current_user.id)
    return MessageResponse(message="Member removed successfully.")


@router.get(
    "/{team_id}/tasks",
    response_model=list[TaskResponse],
    summary="List team tasks",
)
async def get_team_tasks(
    team_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """List all tasks belonging to a team. Must be a team member."""
    return await list_team_tasks(db, team_id, current_user.id)
