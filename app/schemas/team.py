import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.team import TeamRole
from app.schemas.user import UserPublic


# --- Request Schemas ---


class TeamCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = Field(None, max_length=2000)


class TeamUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = Field(None, max_length=2000)


class TeamMemberAdd(BaseModel):
    user_id: uuid.UUID
    role: TeamRole = TeamRole.MEMBER


# --- Response Schemas ---


class TeamMemberResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    team_id: uuid.UUID
    role: TeamRole
    joined_at: datetime
    user: UserPublic | None = None

    model_config = {"from_attributes": True}


class TeamResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TeamDetailResponse(TeamResponse):
    """Team with expanded owner and member info."""
    owner: UserPublic | None = None
    members: list[TeamMemberResponse] = []

    model_config = {"from_attributes": True}


class TeamListResponse(BaseModel):
    items: list[TeamResponse]
    total: int
