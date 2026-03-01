import io
import os
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient


async def _create_task(client: AsyncClient, **overrides) -> dict:
    """Helper to create a task."""
    data = {"title": "Test Task", "description": "A test task"}
    data.update(overrides)
    response = await client.post("/api/v1/tasks/", json=data)
    assert response.status_code == 201, response.text
    return response.json()


# ====================
# Comment Tests
# ====================


class TestCreateComment:
    async def test_create_comment_success(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "This is a comment"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["content"] == "This is a comment"
        assert data["task_id"] == task["id"]
        assert data["user"] is not None
        assert data["user"]["username"] == "testuser"

    async def test_create_comment_task_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.post(
            f"/api/v1/tasks/{fake_id}/comments",
            json={"content": "Nope"},
        )
        assert response.status_code == 404

    async def test_create_comment_empty_content(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": ""},
        )
        assert response.status_code == 422

    async def test_create_comment_unauthenticated(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/tasks/00000000-0000-0000-0000-000000000000/comments",
            json={"content": "Nope"},
        )
        assert response.status_code == 401


class TestListComments:
    async def test_list_comments_empty(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.get(
            f"/api/v1/tasks/{task['id']}/comments"
        )
        assert response.status_code == 200
        assert response.json() == []

    async def test_list_comments_returns_all(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "Comment 1"},
        )
        await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "Comment 2"},
        )

        response = await authenticated_client.get(
            f"/api/v1/tasks/{task['id']}/comments"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["content"] == "Comment 1"
        assert data[1]["content"] == "Comment 2"

    async def test_list_comments_task_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.get(
            f"/api/v1/tasks/{fake_id}/comments"
        )
        assert response.status_code == 404


class TestUpdateComment:
    async def test_update_comment_success(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        comment_resp = await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "Original"},
        )
        comment_id = comment_resp.json()["id"]

        response = await authenticated_client.put(
            f"/api/v1/tasks/comments/{comment_id}",
            json={"content": "Updated"},
        )
        assert response.status_code == 200
        assert response.json()["content"] == "Updated"

    async def test_update_comment_forbidden_for_non_author(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)
        comment_resp = await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "My comment"},
        )
        comment_id = comment_resp.json()["id"]

        response = await second_user_client.put(
            f"/api/v1/tasks/comments/{comment_id}",
            json={"content": "Hacked"},
        )
        assert response.status_code == 403

    async def test_update_comment_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.put(
            f"/api/v1/tasks/comments/{fake_id}",
            json={"content": "Nope"},
        )
        assert response.status_code == 404


class TestDeleteComment:
    async def test_delete_comment_success(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        comment_resp = await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "To be deleted"},
        )
        comment_id = comment_resp.json()["id"]

        response = await authenticated_client.delete(
            f"/api/v1/tasks/comments/{comment_id}"
        )
        assert response.status_code == 200

        # Verify it's gone
        comments = await authenticated_client.get(
            f"/api/v1/tasks/{task['id']}/comments"
        )
        assert len(comments.json()) == 0

    async def test_delete_comment_forbidden_for_non_author(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)
        comment_resp = await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/comments",
            json={"content": "My comment"},
        )
        comment_id = comment_resp.json()["id"]

        response = await second_user_client.delete(
            f"/api/v1/tasks/comments/{comment_id}"
        )
        assert response.status_code == 403


# ====================
# Attachment Tests
# ====================


class TestUploadAttachment:
    async def test_upload_attachment_success(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)

        # Mock the file save to avoid actual disk writes in tests
        with patch("app.services.comment.save_upload", new_callable=AsyncMock) as mock_save:
            response = await authenticated_client.post(
                f"/api/v1/tasks/{task['id']}/attachments",
                files={"file": ("test.txt", b"hello world", "text/plain")},
            )
            assert response.status_code == 201
            data = response.json()
            assert data["filename"] == "test.txt"
            assert data["content_type"] == "text/plain"
            assert data["file_size"] == 11
            assert data["task_id"] == task["id"]
            mock_save.assert_called_once()

    async def test_upload_attachment_task_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.post(
            f"/api/v1/tasks/{fake_id}/attachments",
            files={"file": ("test.txt", b"hello", "text/plain")},
        )
        assert response.status_code == 404

    async def test_upload_attachment_invalid_type(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.post(
            f"/api/v1/tasks/{task['id']}/attachments",
            files={"file": ("hack.exe", b"malware", "application/x-msdownload")},
        )
        assert response.status_code == 400

    async def test_upload_attachment_unauthenticated(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/tasks/00000000-0000-0000-0000-000000000000/attachments",
            files={"file": ("test.txt", b"hello", "text/plain")},
        )
        assert response.status_code == 401


class TestListAttachments:
    async def test_list_attachments_empty(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.get(
            f"/api/v1/tasks/{task['id']}/attachments"
        )
        assert response.status_code == 200
        assert response.json() == []

    async def test_list_attachments_returns_all(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)

        with patch("app.services.comment.save_upload", new_callable=AsyncMock):
            await authenticated_client.post(
                f"/api/v1/tasks/{task['id']}/attachments",
                files={"file": ("file1.txt", b"content1", "text/plain")},
            )
            await authenticated_client.post(
                f"/api/v1/tasks/{task['id']}/attachments",
                files={"file": ("file2.txt", b"content2", "text/plain")},
            )

        response = await authenticated_client.get(
            f"/api/v1/tasks/{task['id']}/attachments"
        )
        assert response.status_code == 200
        assert len(response.json()) == 2


class TestDeleteAttachment:
    async def test_delete_attachment_success(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)

        with patch("app.services.comment.save_upload", new_callable=AsyncMock):
            upload_resp = await authenticated_client.post(
                f"/api/v1/tasks/{task['id']}/attachments",
                files={"file": ("test.txt", b"hello", "text/plain")},
            )
        attachment_id = upload_resp.json()["id"]

        with patch("app.services.comment.delete_upload", new_callable=AsyncMock) as mock_del:
            response = await authenticated_client.delete(
                f"/api/v1/tasks/attachments/{attachment_id}"
            )
            assert response.status_code == 200
            mock_del.assert_called_once()

        # Verify it's gone
        attachments = await authenticated_client.get(
            f"/api/v1/tasks/{task['id']}/attachments"
        )
        assert len(attachments.json()) == 0

    async def test_delete_attachment_forbidden_for_non_uploader(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)

        with patch("app.services.comment.save_upload", new_callable=AsyncMock):
            upload_resp = await authenticated_client.post(
                f"/api/v1/tasks/{task['id']}/attachments",
                files={"file": ("test.txt", b"hello", "text/plain")},
            )
        attachment_id = upload_resp.json()["id"]

        response = await second_user_client.delete(
            f"/api/v1/tasks/attachments/{attachment_id}"
        )
        assert response.status_code == 403

    async def test_delete_attachment_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.delete(
            f"/api/v1/tasks/attachments/{fake_id}"
        )
        assert response.status_code == 404
