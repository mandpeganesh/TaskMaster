import pytest
from httpx import AsyncClient


class TestRegister:
    async def test_register_success(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "newuser@example.com",
                "username": "newuser",
                "full_name": "New User",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newuser@example.com"
        assert data["username"] == "newuser"
        assert data["full_name"] == "New User"
        assert data["is_active"] is True
        assert "id" in data
        assert "hashed_password" not in data

    async def test_register_duplicate_email(self, client: AsyncClient):
        user_data = {
            "email": "dup@example.com",
            "username": "user1",
            "full_name": "User One",
            "password": "securepassword123",
        }
        await client.post("/api/v1/auth/register", json=user_data)

        # Try registering with the same email
        user_data["username"] = "user2"
        response = await client.post("/api/v1/auth/register", json=user_data)
        assert response.status_code == 409
        assert "email" in response.json()["detail"].lower()

    async def test_register_duplicate_username(self, client: AsyncClient):
        user_data = {
            "email": "user1@example.com",
            "username": "sameuser",
            "full_name": "User One",
            "password": "securepassword123",
        }
        await client.post("/api/v1/auth/register", json=user_data)

        user_data["email"] = "user2@example.com"
        response = await client.post("/api/v1/auth/register", json=user_data)
        assert response.status_code == 409
        assert "username" in response.json()["detail"].lower()

    async def test_register_invalid_email(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "not-an-email",
                "username": "testuser",
                "full_name": "Test User",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 422

    async def test_register_short_password(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "username": "testuser",
                "full_name": "Test User",
                "password": "short",
            },
        )
        assert response.status_code == 422

    async def test_register_invalid_username(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "username": "no spaces!",
                "full_name": "Test User",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 422


class TestLogin:
    async def test_login_success(self, client: AsyncClient):
        # Register first
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "login@example.com",
                "username": "loginuser",
                "full_name": "Login User",
                "password": "securepassword123",
            },
        )

        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "login@example.com",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_wrong_password(self, client: AsyncClient):
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "wrong@example.com",
                "username": "wronguser",
                "full_name": "Wrong User",
                "password": "securepassword123",
            },
        )

        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "wrong@example.com",
                "password": "wrongpassword",
            },
        )
        assert response.status_code == 401

    async def test_login_nonexistent_user(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "nobody@example.com",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 401


class TestRefreshToken:
    async def test_refresh_success(self, client: AsyncClient):
        # Register and login
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "refresh@example.com",
                "username": "refreshuser",
                "full_name": "Refresh User",
                "password": "securepassword123",
            },
        )
        login_response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "refresh@example.com",
                "password": "securepassword123",
            },
        )
        tokens = login_response.json()

        # Use refresh token
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    async def test_refresh_invalid_token(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid-token"},
        )
        assert response.status_code == 401

    async def test_refresh_with_access_token_rejected(self, client: AsyncClient):
        """Access tokens should not work as refresh tokens."""
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "refresh2@example.com",
                "username": "refreshuser2",
                "full_name": "Refresh User 2",
                "password": "securepassword123",
            },
        )
        login_response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "refresh2@example.com",
                "password": "securepassword123",
            },
        )
        tokens = login_response.json()

        # Try using access token as refresh token
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["access_token"]},
        )
        assert response.status_code == 401


class TestLogout:
    async def test_logout_success(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post("/api/v1/auth/logout")
        assert response.status_code == 200
        assert "logged out" in response.json()["message"].lower()

    async def test_logout_unauthenticated(self, client: AsyncClient):
        response = await client.post("/api/v1/auth/logout")
        assert response.status_code == 401
