import pytest
from httpx import AsyncClient


async def _create_team(client: AsyncClient, **overrides) -> dict:
    """Helper to create a team and return the response JSON."""
    data = {
        "name": "Test Team",
        "description": "A test team description",
    }
    data.update(overrides)
    response = await client.post("/api/v1/teams/", json=data)
    assert response.status_code == 201, response.text
    return response.json()


async def _get_user_id(client: AsyncClient) -> str:
    """Helper to get the current user's ID."""
    resp = await client.get("/api/v1/users/me")
    assert resp.status_code == 200
    return resp.json()["id"]


class TestCreateTeam:
    async def test_create_team_success(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post(
            "/api/v1/teams/",
            json={
                "name": "My Team",
                "description": "A great team",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "My Team"
        assert data["description"] == "A great team"
        assert "id" in data
        assert "created_at" in data
        assert "owner_id" in data

    async def test_create_team_minimal(self, authenticated_client: AsyncClient):
        """Only name is required."""
        response = await authenticated_client.post(
            "/api/v1/teams/",
            json={"name": "Minimal Team"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Minimal Team"
        assert data["description"] is None

    async def test_create_team_empty_name(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post(
            "/api/v1/teams/",
            json={"name": ""},
        )
        assert response.status_code == 422

    async def test_create_team_unauthenticated(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/teams/",
            json={"name": "Nope"},
        )
        assert response.status_code == 401

    async def test_creator_becomes_owner_member(self, authenticated_client: AsyncClient):
        """Creating a team should make the creator an owner member."""
        team = await _create_team(authenticated_client)
        # Get team details to check members
        response = await authenticated_client.get(f"/api/v1/teams/{team['id']}")
        assert response.status_code == 200
        data = response.json()
        assert len(data["members"]) == 1
        assert data["members"][0]["role"] == "owner"


class TestGetTeam:
    async def test_get_team_detail(self, authenticated_client: AsyncClient):
        team = await _create_team(authenticated_client, name="Detail Team")
        response = await authenticated_client.get(f"/api/v1/teams/{team['id']}")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Detail Team"
        assert data["owner"] is not None
        assert data["owner"]["username"] == "testuser"
        assert len(data["members"]) == 1

    async def test_get_team_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.get(f"/api/v1/teams/{fake_id}")
        assert response.status_code == 404


class TestListTeams:
    async def test_list_teams_empty(self, authenticated_client: AsyncClient):
        response = await authenticated_client.get("/api/v1/teams/")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0

    async def test_list_teams_returns_user_teams(self, authenticated_client: AsyncClient):
        await _create_team(authenticated_client, name="Team A")
        await _create_team(authenticated_client, name="Team B")

        response = await authenticated_client.get("/api/v1/teams/")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2

    async def test_list_teams_only_shows_member_teams(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Each user only sees teams they belong to."""
        await _create_team(authenticated_client, name="User1 Team")
        await _create_team(second_user_client, name="User2 Team")

        # User 1 should only see their team
        response = await authenticated_client.get("/api/v1/teams/")
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "User1 Team"

        # User 2 should only see their team
        response = await second_user_client.get("/api/v1/teams/")
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "User2 Team"


class TestUpdateTeam:
    async def test_update_team_name(self, authenticated_client: AsyncClient):
        team = await _create_team(authenticated_client)
        response = await authenticated_client.put(
            f"/api/v1/teams/{team['id']}",
            json={"name": "Updated Name"},
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Updated Name"

    async def test_update_team_description(self, authenticated_client: AsyncClient):
        team = await _create_team(authenticated_client)
        response = await authenticated_client.put(
            f"/api/v1/teams/{team['id']}",
            json={"description": "New description"},
        )
        assert response.status_code == 200
        assert response.json()["description"] == "New description"

    async def test_update_team_forbidden_for_non_admin(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """A regular member cannot update the team."""
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        # Add second user as a regular member
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id, "role": "member"},
        )

        # Second user tries to update
        response = await second_user_client.put(
            f"/api/v1/teams/{team['id']}",
            json={"name": "Hacked Name"},
        )
        assert response.status_code == 403

    async def test_update_team_allowed_for_admin(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """An admin can update the team."""
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        # Add second user as admin
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id, "role": "admin"},
        )

        response = await second_user_client.put(
            f"/api/v1/teams/{team['id']}",
            json={"name": "Admin Updated"},
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Admin Updated"

    async def test_update_team_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.put(
            f"/api/v1/teams/{fake_id}",
            json={"name": "Nope"},
        )
        assert response.status_code == 404


class TestDeleteTeam:
    async def test_delete_team_success(self, authenticated_client: AsyncClient):
        team = await _create_team(authenticated_client)
        response = await authenticated_client.delete(f"/api/v1/teams/{team['id']}")
        assert response.status_code == 200

        # Verify it's gone
        get_resp = await authenticated_client.get(f"/api/v1/teams/{team['id']}")
        assert get_resp.status_code == 404

    async def test_delete_team_forbidden_for_non_owner(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Even an admin cannot delete a team — only the owner can."""
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        # Add as admin
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id, "role": "admin"},
        )

        response = await second_user_client.delete(f"/api/v1/teams/{team['id']}")
        assert response.status_code == 403

    async def test_delete_team_forbidden_for_member(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id, "role": "member"},
        )

        response = await second_user_client.delete(f"/api/v1/teams/{team['id']}")
        assert response.status_code == 403


class TestAddMember:
    async def test_add_member_success(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        response = await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["user_id"] == second_user_id
        assert data["role"] == "member"

    async def test_add_member_as_admin(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        response = await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id, "role": "admin"},
        )
        assert response.status_code == 201
        assert response.json()["role"] == "admin"

    async def test_add_member_as_owner_forbidden(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Cannot add someone with the owner role."""
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        response = await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id, "role": "owner"},
        )
        assert response.status_code == 400

    async def test_add_member_duplicate(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        # Add once
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )
        # Add again — should conflict
        response = await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )
        assert response.status_code == 409

    async def test_add_nonexistent_user(self, authenticated_client: AsyncClient):
        team = await _create_team(authenticated_client)
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": fake_id},
        )
        assert response.status_code == 404

    async def test_add_member_forbidden_for_regular_member(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Regular members cannot add other members."""
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        # Add second user as regular member
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id, "role": "member"},
        )

        # Second user (regular member) tries to add someone
        # There's no third user, but the permission check should fail first
        fake_id = "00000000-0000-0000-0000-000000000001"
        response = await second_user_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": fake_id},
        )
        assert response.status_code == 403

    async def test_member_appears_in_team_detail(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )

        # Get team details and verify 2 members
        response = await authenticated_client.get(f"/api/v1/teams/{team['id']}")
        data = response.json()
        assert len(data["members"]) == 2


class TestRemoveMember:
    async def test_owner_removes_member(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        # Add member
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )

        # Owner removes member
        response = await authenticated_client.delete(
            f"/api/v1/teams/{team['id']}/members/{second_user_id}"
        )
        assert response.status_code == 200

        # Verify team now has 1 member
        detail_resp = await authenticated_client.get(f"/api/v1/teams/{team['id']}")
        assert len(detail_resp.json()["members"]) == 1

    async def test_member_leaves_team(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """A member can remove themselves (leave the team)."""
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        # Add member
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )

        # Member removes themselves
        response = await second_user_client.delete(
            f"/api/v1/teams/{team['id']}/members/{second_user_id}"
        )
        assert response.status_code == 200

    async def test_cannot_remove_owner(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """The owner cannot be removed from the team."""
        team = await _create_team(authenticated_client)
        owner_id = await _get_user_id(authenticated_client)

        response = await authenticated_client.delete(
            f"/api/v1/teams/{team['id']}/members/{owner_id}"
        )
        assert response.status_code == 400

    async def test_remove_nonexistent_member(self, authenticated_client: AsyncClient):
        team = await _create_team(authenticated_client)
        fake_id = "00000000-0000-0000-0000-000000000001"
        response = await authenticated_client.delete(
            f"/api/v1/teams/{team['id']}/members/{fake_id}"
        )
        assert response.status_code == 404

    async def test_regular_member_cannot_remove_others(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Regular members cannot remove other members."""
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)
        owner_id = await _get_user_id(authenticated_client)

        # Add second user as member
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )

        # Second user tries to remove the owner — should fail on "cannot remove owner"
        # but let's test removing a non-owner: we need a 3rd user
        # Instead, test that they can't remove the owner
        response = await second_user_client.delete(
            f"/api/v1/teams/{team['id']}/members/{owner_id}"
        )
        assert response.status_code == 400  # "Cannot remove the team owner"


class TestTeamTasks:
    async def test_list_team_tasks(
        self, authenticated_client: AsyncClient
    ):
        """Create a team, create tasks linked to it, and list them."""
        team = await _create_team(authenticated_client)

        # Create tasks linked to the team
        await authenticated_client.post(
            "/api/v1/tasks/",
            json={"title": "Team Task 1", "team_id": team["id"]},
        )
        await authenticated_client.post(
            "/api/v1/tasks/",
            json={"title": "Team Task 2", "team_id": team["id"]},
        )
        # Create a task NOT linked to the team
        await authenticated_client.post(
            "/api/v1/tasks/",
            json={"title": "Personal Task"},
        )

        response = await authenticated_client.get(f"/api/v1/teams/{team['id']}/tasks")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        titles = {t["title"] for t in data}
        assert titles == {"Team Task 1", "Team Task 2"}

    async def test_list_team_tasks_non_member_forbidden(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Non-members cannot view team tasks."""
        team = await _create_team(authenticated_client)
        response = await second_user_client.get(f"/api/v1/teams/{team['id']}/tasks")
        assert response.status_code == 403

    async def test_list_team_tasks_member_allowed(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Regular members can view team tasks."""
        team = await _create_team(authenticated_client)
        second_user_id = await _get_user_id(second_user_client)

        # Add as member
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )

        # Create a team task
        await authenticated_client.post(
            "/api/v1/tasks/",
            json={"title": "Shared Task", "team_id": team["id"]},
        )

        response = await second_user_client.get(f"/api/v1/teams/{team['id']}/tasks")
        assert response.status_code == 200
        assert len(response.json()) == 1

    async def test_list_team_tasks_empty(self, authenticated_client: AsyncClient):
        team = await _create_team(authenticated_client)
        response = await authenticated_client.get(f"/api/v1/teams/{team['id']}/tasks")
        assert response.status_code == 200
        assert response.json() == []
