"""create teams and team_members tables

Revision ID: 003
Revises: 002
Create Date: 2026-03-01
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create team_role enum type explicitly, then use create_type=False in columns
    team_role = postgresql.ENUM("owner", "admin", "member", name="team_role", create_type=False)
    team_role.create(op.get_bind(), checkfirst=True)

    # Create teams table
    op.create_table(
        "teams",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
    )

    # Create team_members table
    op.create_table(
        "team_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("team_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", team_role, nullable=False, server_default="member"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "team_id", name="uq_team_member"),
    )

    # Add foreign key from tasks.team_id to teams.id
    op.create_foreign_key(
        "fk_tasks_team_id_teams",
        "tasks",
        "teams",
        ["team_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # Indexes
    op.create_index(op.f("ix_teams_owner_id"), "teams", ["owner_id"])
    op.create_index(op.f("ix_team_members_user_id"), "team_members", ["user_id"])
    op.create_index(op.f("ix_team_members_team_id"), "team_members", ["team_id"])
    op.create_index(op.f("ix_tasks_team_id"), "tasks", ["team_id"])


def downgrade() -> None:
    # Drop indexes
    op.drop_index(op.f("ix_tasks_team_id"), table_name="tasks")
    op.drop_index(op.f("ix_team_members_team_id"), table_name="team_members")
    op.drop_index(op.f("ix_team_members_user_id"), table_name="team_members")
    op.drop_index(op.f("ix_teams_owner_id"), table_name="teams")

    # Drop foreign key from tasks
    op.drop_constraint("fk_tasks_team_id_teams", "tasks", type_="foreignkey")

    # Drop tables
    op.drop_table("team_members")
    op.drop_table("teams")

    # Drop enum type
    sa.Enum(name="team_role").drop(op.get_bind(), checkfirst=True)
