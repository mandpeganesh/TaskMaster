import pytest
from httpx import AsyncClient


async def _create_task(client: AsyncClient, **overrides) -> dict:
    """Helper to create a task and return the response JSON."""
    data = {
        "title": "Test Task",
        "description": "A test task description",
        "priority": "medium",
    }
    data.update(overrides)
    response = await client.post("/api/v1/tasks/", json=data)
    assert response.status_code == 201, response.text
    return response.json()


class TestCreateTask:
    async def test_create_task_success(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post(
            "/api/v1/tasks/",
            json={
                "title": "My First Task",
                "description": "This is a task",
                "priority": "high",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "My First Task"
        assert data["description"] == "This is a task"
        assert data["status"] == "open"
        assert data["priority"] == "high"
        assert data["assignee_id"] is None
        assert data["team_id"] is None
        assert "id" in data
        assert "created_at" in data

    async def test_create_task_minimal(self, authenticated_client: AsyncClient):
        """Only title is required."""
        response = await authenticated_client.post(
            "/api/v1/tasks/",
            json={"title": "Minimal Task"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Minimal Task"
        assert data["status"] == "open"
        assert data["priority"] == "medium"

    async def test_create_task_with_assignee(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        # Get the second user's ID
        me_resp = await second_user_client.get("/api/v1/users/me")
        second_user_id = me_resp.json()["id"]

        response = await authenticated_client.post(
            "/api/v1/tasks/",
            json={
                "title": "Assigned Task",
                "assignee_id": second_user_id,
            },
        )
        assert response.status_code == 201
        assert response.json()["assignee_id"] == second_user_id

    async def test_create_task_invalid_assignee(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post(
            "/api/v1/tasks/",
            json={
                "title": "Bad Assign",
                "assignee_id": "00000000-0000-0000-0000-000000000000",
            },
        )
        assert response.status_code == 404

    async def test_create_task_empty_title(self, authenticated_client: AsyncClient):
        response = await authenticated_client.post(
            "/api/v1/tasks/",
            json={"title": ""},
        )
        assert response.status_code == 422

    async def test_create_task_unauthenticated(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/tasks/",
            json={"title": "Nope"},
        )
        assert response.status_code == 401


class TestGetTask:
    async def test_get_task_detail(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client, title="Detail Task")
        response = await authenticated_client.get(f"/api/v1/tasks/{task['id']}")
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Detail Task"
        assert data["creator"] is not None
        assert data["creator"]["username"] == "testuser"

    async def test_get_task_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.get(f"/api/v1/tasks/{fake_id}")
        assert response.status_code == 404


class TestUpdateTask:
    async def test_update_task_title(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.put(
            f"/api/v1/tasks/{task['id']}",
            json={"title": "Updated Title"},
        )
        assert response.status_code == 200
        assert response.json()["title"] == "Updated Title"

    async def test_update_task_description(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.put(
            f"/api/v1/tasks/{task['id']}",
            json={"description": "Updated description"},
        )
        assert response.status_code == 200
        assert response.json()["description"] == "Updated description"

    async def test_update_task_priority(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client, priority="low")
        response = await authenticated_client.put(
            f"/api/v1/tasks/{task['id']}",
            json={"priority": "high"},
        )
        assert response.status_code == 200
        assert response.json()["priority"] == "high"

    async def test_update_task_forbidden_for_non_creator(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)
        response = await second_user_client.put(
            f"/api/v1/tasks/{task['id']}",
            json={"title": "Hacked Title"},
        )
        assert response.status_code == 403

    async def test_update_task_not_found(self, authenticated_client: AsyncClient):
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await authenticated_client.put(
            f"/api/v1/tasks/{fake_id}",
            json={"title": "Nope"},
        )
        assert response.status_code == 404


class TestDeleteTask:
    async def test_delete_task_success(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.delete(f"/api/v1/tasks/{task['id']}")
        assert response.status_code == 200

        # Verify it's gone
        get_resp = await authenticated_client.get(f"/api/v1/tasks/{task['id']}")
        assert get_resp.status_code == 404

    async def test_delete_task_forbidden_for_non_creator(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)
        response = await second_user_client.delete(f"/api/v1/tasks/{task['id']}")
        assert response.status_code == 403


class TestAssignTask:
    async def test_assign_task(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)
        me_resp = await second_user_client.get("/api/v1/users/me")
        second_user_id = me_resp.json()["id"]

        response = await authenticated_client.patch(
            f"/api/v1/tasks/{task['id']}/assign",
            json={"assignee_id": second_user_id},
        )
        assert response.status_code == 200
        assert response.json()["assignee_id"] == second_user_id

    async def test_unassign_task(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.patch(
            f"/api/v1/tasks/{task['id']}/assign",
            json={"assignee_id": None},
        )
        assert response.status_code == 200
        assert response.json()["assignee_id"] is None

    async def test_assign_task_invalid_user(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.patch(
            f"/api/v1/tasks/{task['id']}/assign",
            json={"assignee_id": "00000000-0000-0000-0000-000000000000"},
        )
        assert response.status_code == 404

    async def test_assign_task_forbidden_for_non_creator(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)
        response = await second_user_client.patch(
            f"/api/v1/tasks/{task['id']}/assign",
            json={"assignee_id": None},
        )
        assert response.status_code == 403


class TestUpdateTaskStatus:
    async def test_creator_can_update_status(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.patch(
            f"/api/v1/tasks/{task['id']}/status",
            json={"status": "in_progress"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "in_progress"

    async def test_mark_task_completed(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.patch(
            f"/api/v1/tasks/{task['id']}/status",
            json={"status": "completed"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

    async def test_assignee_can_update_status(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        me_resp = await second_user_client.get("/api/v1/users/me")
        second_user_id = me_resp.json()["id"]

        task = await _create_task(authenticated_client, assignee_id=second_user_id)

        response = await second_user_client.patch(
            f"/api/v1/tasks/{task['id']}/status",
            json={"status": "completed"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

    async def test_non_participant_cannot_update_status(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        task = await _create_task(authenticated_client)
        response = await second_user_client.patch(
            f"/api/v1/tasks/{task['id']}/status",
            json={"status": "completed"},
        )
        assert response.status_code == 403

    async def test_invalid_status_value(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client)
        response = await authenticated_client.patch(
            f"/api/v1/tasks/{task['id']}/status",
            json={"status": "invalid_status"},
        )
        assert response.status_code == 422


class TestListTasks:
    async def test_list_tasks_empty(self, authenticated_client: AsyncClient):
        response = await authenticated_client.get("/api/v1/tasks/")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["page"] == 1

    async def test_list_tasks_returns_created_tasks(self, authenticated_client: AsyncClient):
        await _create_task(authenticated_client, title="Task 1")
        await _create_task(authenticated_client, title="Task 2")
        await _create_task(authenticated_client, title="Task 3")

        response = await authenticated_client.get("/api/v1/tasks/")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["items"]) == 3

    async def test_list_tasks_filter_by_status(self, authenticated_client: AsyncClient):
        task = await _create_task(authenticated_client, title="Open Task")
        # Mark one as completed
        task2 = await _create_task(authenticated_client, title="Done Task")
        await authenticated_client.patch(
            f"/api/v1/tasks/{task2['id']}/status",
            json={"status": "completed"},
        )

        response = await authenticated_client.get("/api/v1/tasks/?status=completed")
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "Done Task"

    async def test_list_tasks_filter_by_priority(self, authenticated_client: AsyncClient):
        await _create_task(authenticated_client, title="High", priority="high")
        await _create_task(authenticated_client, title="Low", priority="low")

        response = await authenticated_client.get("/api/v1/tasks/?priority=high")
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "High"

    async def test_list_tasks_search(self, authenticated_client: AsyncClient):
        await _create_task(authenticated_client, title="Deploy backend")
        await _create_task(authenticated_client, title="Fix frontend bug")
        await _create_task(authenticated_client, title="Write documentation")

        response = await authenticated_client.get("/api/v1/tasks/?search=backend")
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "Deploy backend"

    async def test_list_tasks_search_description(self, authenticated_client: AsyncClient):
        await _create_task(
            authenticated_client,
            title="Task A",
            description="This involves database migration",
        )
        await _create_task(
            authenticated_client,
            title="Task B",
            description="This is a UI task",
        )

        response = await authenticated_client.get("/api/v1/tasks/?search=database")
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "Task A"

    async def test_list_tasks_sort_by_title_asc(self, authenticated_client: AsyncClient):
        await _create_task(authenticated_client, title="Charlie")
        await _create_task(authenticated_client, title="Alpha")
        await _create_task(authenticated_client, title="Bravo")

        response = await authenticated_client.get(
            "/api/v1/tasks/?sort_by=title&sort_order=asc"
        )
        data = response.json()
        titles = [t["title"] for t in data["items"]]
        assert titles == ["Alpha", "Bravo", "Charlie"]

    async def test_list_tasks_pagination(self, authenticated_client: AsyncClient):
        for i in range(5):
            await _create_task(authenticated_client, title=f"Task {i}")

        # Page 1
        response = await authenticated_client.get("/api/v1/tasks/?page=1&page_size=2")
        data = response.json()
        assert len(data["items"]) == 2
        assert data["total"] == 5
        assert data["page"] == 1
        assert data["page_size"] == 2
        assert data["total_pages"] == 3

        # Page 3 (last page with 1 item)
        response = await authenticated_client.get("/api/v1/tasks/?page=3&page_size=2")
        data = response.json()
        assert len(data["items"]) == 1

    async def test_list_my_tasks_only(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        # First user creates tasks
        await _create_task(authenticated_client, title="User1 Task")
        # Second user creates tasks
        await _create_task(second_user_client, title="User2 Task")

        # First user lists only their tasks
        response = await authenticated_client.get("/api/v1/tasks/?my_tasks=true")
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "User1 Task"

    async def test_list_tasks_includes_assigned(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        me_resp = await second_user_client.get("/api/v1/users/me")
        second_user_id = me_resp.json()["id"]

        # First user creates and assigns to second user
        await _create_task(
            authenticated_client, title="Assigned to User2", assignee_id=second_user_id
        )

        # Second user sees it in my_tasks
        response = await second_user_client.get("/api/v1/tasks/?my_tasks=true")
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "Assigned to User2"

    async def test_list_tasks_filter_by_assignee(
        self, authenticated_client: AsyncClient, second_user_client: AsyncClient
    ):
        me_resp = await second_user_client.get("/api/v1/users/me")
        second_user_id = me_resp.json()["id"]

        await _create_task(authenticated_client, title="Unassigned")
        await _create_task(
            authenticated_client, title="Assigned", assignee_id=second_user_id
        )

        response = await authenticated_client.get(
            f"/api/v1/tasks/?assignee_id={second_user_id}"
        )
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "Assigned"
