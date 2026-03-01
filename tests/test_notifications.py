import pytest
from httpx import AsyncClient


async def _create_task(client: AsyncClient, **overrides) -> dict:
    data = {"title": "Test Task", "description": "A test task"}
    data.update(overrides)
    response = await client.post("/api/v1/tasks/", json=data)
    assert response.status_code == 201, response.text
    return response.json()


async def _get_user_id(client: AsyncClient) -> str:
    resp = await client.get("/api/v1/users/me")
    assert resp.status_code == 200
    return resp.json()["id"]


class TestListNotifications:
    async def test_list_notifications_empty(self, authenticated_client: AsyncClient):
        response = await authenticated_client.get("/api/v1/notifications/")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["unread_count"] == 0

    async def test_notification_created_on_task_assign(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Assigning a task should create a notification for the assignee."""
        second_user_id = await _get_user_id(second_user_client)
        task = await _create_task(authenticated_client)

        # Assign task to second user
        await authenticated_client.patch(
            f"/api/v1/tasks/{task['id']}/assign",
            json={"assignee_id": second_user_id},
        )

        # Second user should have a notification
        response = await second_user_client.get("/api/v1/notifications/")
        data = response.json()
        assert data["total"] == 1
        assert data["unread_count"] == 1
        assert data["items"][0]["type"] == "task_assigned"
        assert "Test Task" in data["items"][0]["message"]

    async def test_notification_created_on_status_update(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Status updates should notify the other participant."""
        second_user_id = await _get_user_id(second_user_client)
        task = await _create_task(
            authenticated_client, assignee_id=second_user_id
        )

        # Second user (assignee) changes status
        await second_user_client.patch(
            f"/api/v1/tasks/{task['id']}/status",
            json={"status": "completed"},
        )

        # First user (creator) should have a notification
        response = await authenticated_client.get("/api/v1/notifications/")
        data = response.json()
        # Could have 1 or 2 depending on whether assign also notified the second user
        # The creator gets notified about status change
        status_notifications = [
            n for n in data["items"] if n["type"] in ("task_updated", "task_completed")
        ]
        assert len(status_notifications) >= 1

    async def test_notification_created_on_comment(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Adding a comment should notify the task creator."""
        task = await _create_task(authenticated_client)

        # Second user adds a comment
        await second_user_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "A comment from user 2"},
        )

        # First user should have a notification
        response = await authenticated_client.get("/api/v1/notifications/")
        data = response.json()
        comment_notifications = [
            n for n in data["items"] if n["type"] == "comment_added"
        ]
        assert len(comment_notifications) == 1

    async def test_no_self_notification_on_comment(
        self, authenticated_client: AsyncClient
    ):
        """Commenting on your own task shouldn't notify yourself."""
        task = await _create_task(authenticated_client)

        await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "My own comment"},
        )

        response = await authenticated_client.get("/api/v1/notifications/")
        data = response.json()
        assert data["total"] == 0

    async def test_notification_on_team_invite(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        """Adding a member to a team should notify them."""
        second_user_id = await _get_user_id(second_user_client)

        # Create a team
        team_resp = await authenticated_client.post(
            "/api/v1/teams/",
            json={"name": "Notification Team"},
        )
        team = team_resp.json()

        # Add second user
        await authenticated_client.post(
            f"/api/v1/teams/{team['id']}/members",
            json={"user_id": second_user_id},
        )

        # Second user should have a notification
        response = await second_user_client.get("/api/v1/notifications/")
        data = response.json()
        team_notifications = [
            n for n in data["items"] if n["type"] == "team_invite"
        ]
        assert len(team_notifications) == 1


class TestMarkNotificationRead:
    async def test_mark_single_read(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)

        # Second user comments to trigger a notification
        await second_user_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "Trigger notification"},
        )

        # Get notifications
        notif_resp = await authenticated_client.get("/api/v1/notifications/")
        notifications = notif_resp.json()["items"]
        assert len(notifications) >= 1
        notif_id = notifications[0]["id"]
        assert notifications[0]["is_read"] is False

        # Mark as read
        response = await authenticated_client.patch(
            f"/api/v1/notifications/{notif_id}/read"
        )
        assert response.status_code == 200
        assert response.json()["is_read"] is True

    async def test_mark_read_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.patch(
            f"/api/v1/notifications/{fake_id}/read"
        )
        assert response.status_code == 404

    async def test_mark_read_forbidden_for_other_user(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)

        # Second user comments to give first user a notification
        await second_user_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "Trigger notification"},
        )

        notif_resp = await authenticated_client.get("/api/v1/notifications/")
        notif_id = notif_resp.json()["items"][0]["id"]

        # Second user tries to mark first user's notification
        response = await second_user_client.patch(
            f"/api/v1/notifications/{notif_id}/read"
        )
        assert response.status_code == 403


class TestMarkAllRead:
    async def test_mark_all_read(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)

        # Create multiple notifications
        await second_user_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "Comment 1"},
        )
        await second_user_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "Comment 2"},
        )

        # Verify we have unread
        notif_resp = await authenticated_client.get("/api/v1/notifications/")
        assert notif_resp.json()["unread_count"] >= 2

        # Mark all read
        response = await authenticated_client.post("/api/v1/notifications/read-all")
        assert response.status_code == 200

        # Verify all read
        notif_resp = await authenticated_client.get("/api/v1/notifications/")
        assert notif_resp.json()["unread_count"] == 0

    async def test_mark_all_read_when_none(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post("/api/v1/notifications/read-all")
        assert response.status_code == 200
        assert "0" in response.json()["message"]


class TestNotificationUnauthenticated:
    async def test_list_notifications_unauthenticated(self, client: AsyncClient):
        response = await client.get("/api/v1/notifications/")
        assert response.status_code == 401

    async def test_mark_read_unauthenticated(self, client: AsyncClient):
        response = await client.patch(
            "/api/v1/notifications/00000000-0000-0000-0000-000000000000/read"
        )
        assert response.status_code == 401
