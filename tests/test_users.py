import pytest
from httpx import AsyncClient


class TestGetProfile:
    async def test_get_my_profile(self, authenticated_client: AsyncClient):
        response = await authenticated_client.get("/api/v1/users/me")
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "test@example.com"
        assert data["username"] == "testuser"
        assert data["full_name"] == "Test User"
        assert data["is_active"] is True
        assert "id" in data
        assert "hashed_password" not in data

    async def test_get_profile_unauthenticated(self, client: AsyncClient):
        response = await client.get("/api/v1/users/me")
        assert response.status_code == 401


class TestUpdateProfile:
    async def test_update_full_name(self, authenticated_client: AsyncClient):
        response = await authenticated_client.put(
            "/api/v1/users/me",
            json={"full_name": "Updated Name"},
        )
        assert response.status_code == 200
        assert response.json()["full_name"] == "Updated Name"

    async def test_update_username(self, authenticated_client: AsyncClient):
        response = await authenticated_client.put(
            "/api/v1/users/me",
            json={"username": "newusername"},
        )
        assert response.status_code == 200
        assert response.json()["username"] == "newusername"

    async def test_update_username_conflict(self, authenticated_client: AsyncClient):
        # Register another user
        await authenticated_client.post(
            "/api/v1/auth/register",
            json={
                "email": "other@example.com",
                "username": "otheruser",
                "full_name": "Other User",
                "password": "securepassword123",
            },
        )

        # Try to take the other user's username
        response = await authenticated_client.put(
            "/api/v1/users/me",
            json={"username": "otheruser"},
        )
        assert response.status_code == 409

    async def test_update_profile_unauthenticated(self, client: AsyncClient):
        response = await client.put(
            "/api/v1/users/me",
            json={"full_name": "Hacker"},
        )
        assert response.status_code == 401


class TestChangePassword:
    async def test_change_password_success(self, authenticated_client: AsyncClient):
        response = await authenticated_client.put(
            "/api/v1/users/me/password",
            json={
                "current_password": "testpassword123",
                "new_password": "newpassword456",
            },
        )
        assert response.status_code == 200

        # Verify can login with new password
        response = await authenticated_client.post(
            "/api/v1/auth/login",
            json={
                "email": "test@example.com",
                "password": "newpassword456",
            },
        )
        assert response.status_code == 200

    async def test_change_password_wrong_current(self, authenticated_client: AsyncClient):
        response = await authenticated_client.put(
            "/api/v1/users/me/password",
            json={
                "current_password": "wrongpassword",
                "new_password": "newpassword456",
            },
        )
        assert response.status_code == 400


class TestGetPublicProfile:
    async def test_get_public_profile(self, authenticated_client: AsyncClient):
        # Get own ID first
        me_response = await authenticated_client.get("/api/v1/users/me")
        user_id = me_response.json()["id"]

        response = await authenticated_client.get(f"/api/v1/users/{user_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "testuser"
        assert data["full_name"] == "Test User"
        # Public profile should NOT include email
        assert "email" not in data
        assert "hashed_password" not in data

    async def test_get_nonexistent_user(self, client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await client.get(f"/api/v1/users/{fake_id}")
        assert response.status_code == 404
