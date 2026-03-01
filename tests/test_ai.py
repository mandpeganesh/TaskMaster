"""Tests for AI endpoints (generate description, summarize tasks)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient


async def _create_task(client: AsyncClient, **overrides) -> dict:
    """Helper to create a task."""
    data = {"title": "Test Task", "description": "A test task"}
    data.update(overrides)
    response = await client.post("/api/v1/tasks/", json=data)
    assert response.status_code == 201, response.text
    return response.json()


def _mock_openai_response(content: str) -> MagicMock:
    """Build a mock ChatCompletion response."""
    mock_message = MagicMock()
    mock_message.content = content
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


# ====================
# Generate Description Tests
# ====================


class TestGenerateDescription:
    async def test_generate_description_success(self, authenticated_client: AsyncClient):
        mock_resp = _mock_openai_response(
            "Implement the user login feature with email and password validation."
        )

        with patch("app.services.ai._get_openai_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_resp)
            mock_get_client.return_value = mock_client

            response = await authenticated_client.post(
                "/api/v1/ai/generate-description",
                json={"title": "Implement user login"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Implement user login"
        assert "login" in data["generated_description"].lower()

    async def test_generate_description_with_context(self, authenticated_client: AsyncClient):
        mock_resp = _mock_openai_response(
            "Build a REST API endpoint for the e-commerce checkout flow."
        )

        with patch("app.services.ai._get_openai_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_resp)
            mock_get_client.return_value = mock_client

            response = await authenticated_client.post(
                "/api/v1/ai/generate-description",
                json={
                    "title": "Build checkout API",
                    "context": "E-commerce platform using FastAPI",
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Build checkout API"
        assert len(data["generated_description"]) > 0

    async def test_generate_description_empty_title(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post(
            "/api/v1/ai/generate-description",
            json={"title": ""},
        )
        assert response.status_code == 422

    async def test_generate_description_missing_title(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post(
            "/api/v1/ai/generate-description",
            json={},
        )
        assert response.status_code == 422

    async def test_generate_description_unauthenticated(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/ai/generate-description",
            json={"title": "Some task"},
        )
        assert response.status_code == 401

    async def test_generate_description_no_api_key(self, authenticated_client: AsyncClient):
        """When the OpenAI API key is not configured, return 503."""
        with patch("app.services.ai.settings") as mock_settings:
            mock_settings.openai_api_key = ""

            response = await authenticated_client.post(
                "/api/v1/ai/generate-description",
                json={"title": "Some task"},
            )

        assert response.status_code == 503
        assert "API key" in response.json()["detail"]

    async def test_generate_description_openai_error(self, authenticated_client: AsyncClient):
        """When OpenAI returns an error, return 502."""
        with patch("app.services.ai._get_openai_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=Exception("OpenAI API error")
            )
            mock_get_client.return_value = mock_client

            response = await authenticated_client.post(
                "/api/v1/ai/generate-description",
                json={"title": "Some task"},
            )

        assert response.status_code == 502
        assert "Failed to generate" in response.json()["detail"]


# ====================
# Summarize Tasks Tests
# ====================


class TestSummarizeTasks:
    async def test_summarize_tasks_success(self, authenticated_client: AsyncClient):
        task1 = await _create_task(authenticated_client, title="Design database schema")
        task2 = await _create_task(authenticated_client, title="Write API tests")

        mock_resp = _mock_openai_response(
            "You have 2 tasks: one focused on database design and another on testing."
        )

        with patch("app.services.ai._get_openai_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_resp)
            mock_get_client.return_value = mock_client

            response = await authenticated_client.post(
                "/api/v1/ai/summarize-tasks",
                json={"task_ids": [task1["id"], task2["id"]]},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["task_count"] == 2
        assert len(data["summary"]) > 0

    async def test_summarize_tasks_single_task(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client, title="Fix login bug")

        mock_resp = _mock_openai_response("There is 1 task about fixing a login bug.")

        with patch("app.services.ai._get_openai_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_resp)
            mock_get_client.return_value = mock_client

            response = await authenticated_client.post(
                "/api/v1/ai/summarize-tasks",
                json={"task_ids": [task["id"]]},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["task_count"] == 1

    async def test_summarize_tasks_no_accessible_tasks(self, authenticated_client: AsyncClient):
        """Providing task IDs that don't belong to the user returns 400."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.post(
            "/api/v1/ai/summarize-tasks",
            json={"task_ids": [fake_id]},
        )
        assert response.status_code == 400
        assert "No accessible tasks" in response.json()["detail"]

    async def test_summarize_tasks_invalid_ids(self, authenticated_client: AsyncClient):
        """Providing entirely invalid UUIDs returns 400."""
        response = await authenticated_client.post(
            "/api/v1/ai/summarize-tasks",
            json={"task_ids": ["not-a-uuid", "also-bad"]},
        )
        assert response.status_code == 400
        assert "No valid task" in response.json()["detail"] or "No accessible" in response.json()["detail"]

    async def test_summarize_tasks_empty_list(self, authenticated_client: AsyncClient):
        """Empty task_ids list should fail validation."""
        response = await authenticated_client.post(
            "/api/v1/ai/summarize-tasks",
            json={"task_ids": []},
        )
        assert response.status_code == 422

    async def test_summarize_tasks_unauthenticated(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/ai/summarize-tasks",
            json={"task_ids": ["00000000-0000-0000-0000-000000000000"]},
        )
        assert response.status_code == 401

    async def test_summarize_tasks_openai_error(self, authenticated_client: AsyncClient):
        """When OpenAI fails during summarization, return 502."""
        task = await _create_task(authenticated_client, title="Some task")

        with patch("app.services.ai._get_openai_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=Exception("OpenAI API error")
            )
            mock_get_client.return_value = mock_client

            response = await authenticated_client.post(
                "/api/v1/ai/summarize-tasks",
                json={"task_ids": [task["id"]]},
            )

        assert response.status_code == 502
        assert "Failed to summarize" in response.json()["detail"]

    async def test_summarize_only_accessible_tasks(
        self,
        authenticated_client: AsyncClient,
        second_user_client: AsyncClient,
    ):
        """User can only summarize their own tasks (created by or assigned to)."""
        # Create task as first user
        task1 = await _create_task(authenticated_client, title="First user's task")
        # Create task as second user
        task2 = await _create_task(second_user_client, title="Second user's task")

        mock_resp = _mock_openai_response("Summary of 1 task.")

        with patch("app.services.ai._get_openai_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_resp)
            mock_get_client.return_value = mock_client

            # First user tries to summarize both tasks — should only get their own
            response = await authenticated_client.post(
                "/api/v1/ai/summarize-tasks",
                json={"task_ids": [task1["id"], task2["id"]]},
            )

        assert response.status_code == 200
        data = response.json()
        # Only the first user's task should be included
        assert data["task_count"] == 1
