"""API client for communicating with the TaskMaster backend."""

import requests
import streamlit as st

API_BASE = "http://localhost:8000/api/v1"


def _headers() -> dict:
    """Return auth headers if a token exists in session state."""
    token = st.session_state.get("access_token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def _handle_response(resp: requests.Response, success_code: int = 200) -> dict | list | None:
    """Check response status and return JSON, or show error via Streamlit."""
    if resp.status_code == success_code:
        return resp.json()
    # Attempt token refresh on 401
    if resp.status_code == 401 and st.session_state.get("refresh_token"):
        new_tokens = refresh_token()
        if new_tokens:
            # Retry the original request with new token
            resp.request.headers["Authorization"] = f"Bearer {new_tokens['access_token']}"
            retry = requests.request(
                method=resp.request.method,
                url=resp.request.url,
                headers={**dict(resp.request.headers), "Authorization": f"Bearer {new_tokens['access_token']}"},
                data=resp.request.body,
            )
            if retry.status_code == success_code:
                return retry.json()
        # If refresh also failed, force logout
        st.session_state.clear()
        st.error("Session expired. Please log in again.")
        st.rerun()
        return None
    # Parse error detail
    try:
        detail = resp.json().get("detail", resp.text)
    except Exception:
        detail = resp.text
    st.error(f"Error ({resp.status_code}): {detail}")
    return None


# ─── Auth ────────────────────────────────────────────────────────────────


def register(email: str, username: str, full_name: str, password: str) -> dict | None:
    resp = requests.post(f"{API_BASE}/auth/register", json={
        "email": email, "username": username, "full_name": full_name, "password": password,
    })
    return _handle_response(resp, 201)


def login(email: str, password: str) -> dict | None:
    resp = requests.post(f"{API_BASE}/auth/login", json={
        "email": email, "password": password,
    })
    return _handle_response(resp, 200)


def refresh_token() -> dict | None:
    resp = requests.post(f"{API_BASE}/auth/refresh", json={
        "refresh_token": st.session_state.get("refresh_token", ""),
    })
    if resp.status_code == 200:
        tokens = resp.json()
        st.session_state["access_token"] = tokens["access_token"]
        st.session_state["refresh_token"] = tokens["refresh_token"]
        return tokens
    return None


def logout() -> None:
    requests.post(f"{API_BASE}/auth/logout", headers=_headers())
    st.session_state.clear()


# ─── Users ───────────────────────────────────────────────────────────────


def get_me() -> dict | None:
    resp = requests.get(f"{API_BASE}/users/me", headers=_headers())
    return _handle_response(resp)


def update_profile(full_name: str | None = None, username: str | None = None) -> dict | None:
    payload = {}
    if full_name is not None:
        payload["full_name"] = full_name
    if username is not None:
        payload["username"] = username
    resp = requests.put(f"{API_BASE}/users/me", json=payload, headers=_headers())
    return _handle_response(resp)


def change_password(current_password: str, new_password: str) -> dict | None:
    resp = requests.put(f"{API_BASE}/users/me/password", json={
        "current_password": current_password, "new_password": new_password,
    }, headers=_headers())
    return _handle_response(resp)


def get_user(user_id: str) -> dict | None:
    resp = requests.get(f"{API_BASE}/users/{user_id}", headers=_headers())
    return _handle_response(resp)


# ─── Tasks ───────────────────────────────────────────────────────────────


def create_task(title: str, description: str | None = None, priority: str = "medium",
                due_date: str | None = None, assignee_id: str | None = None,
                team_id: str | None = None) -> dict | None:
    payload: dict = {"title": title, "priority": priority}
    if description:
        payload["description"] = description
    if due_date:
        payload["due_date"] = due_date
    if assignee_id:
        payload["assignee_id"] = assignee_id
    if team_id:
        payload["team_id"] = team_id
    resp = requests.post(f"{API_BASE}/tasks/", json=payload, headers=_headers())
    return _handle_response(resp, 201)


def list_tasks(status: str | None = None, priority: str | None = None,
               search: str | None = None, sort_by: str = "created_at",
               sort_order: str = "desc", page: int = 1, page_size: int = 20,
               assignee_id: str | None = None, team_id: str | None = None,
               my_tasks: bool = False) -> dict | None:
    params: dict = {
        "sort_by": sort_by, "sort_order": sort_order,
        "page": page, "page_size": page_size,
    }
    if status:
        params["status"] = status
    if priority:
        params["priority"] = priority
    if search:
        params["search"] = search
    if assignee_id:
        params["assignee_id"] = assignee_id
    if team_id:
        params["team_id"] = team_id
    if my_tasks:
        params["my_tasks"] = "true"
    resp = requests.get(f"{API_BASE}/tasks/", params=params, headers=_headers())
    return _handle_response(resp)


def get_task(task_id: str) -> dict | None:
    resp = requests.get(f"{API_BASE}/tasks/{task_id}", headers=_headers())
    return _handle_response(resp)


def update_task(task_id: str, **kwargs) -> dict | None:
    resp = requests.put(f"{API_BASE}/tasks/{task_id}", json=kwargs, headers=_headers())
    return _handle_response(resp)


def delete_task(task_id: str) -> dict | None:
    resp = requests.delete(f"{API_BASE}/tasks/{task_id}", headers=_headers())
    return _handle_response(resp)


def assign_task(task_id: str, assignee_id: str | None) -> dict | None:
    resp = requests.patch(f"{API_BASE}/tasks/{task_id}/assign",
                          json={"assignee_id": assignee_id}, headers=_headers())
    return _handle_response(resp)


def update_task_status(task_id: str, status: str) -> dict | None:
    resp = requests.patch(f"{API_BASE}/tasks/{task_id}/status",
                          json={"status": status}, headers=_headers())
    return _handle_response(resp)


# ─── Comments ────────────────────────────────────────────────────────────


def create_comment(task_id: str, content: str) -> dict | None:
    resp = requests.post(f"{API_BASE}/tasks/{task_id}/comments",
                         json={"content": content}, headers=_headers())
    return _handle_response(resp, 201)


def list_comments(task_id: str) -> list | None:
    resp = requests.get(f"{API_BASE}/tasks/{task_id}/comments", headers=_headers())
    return _handle_response(resp)


def update_comment(comment_id: str, content: str) -> dict | None:
    resp = requests.put(f"{API_BASE}/tasks/comments/{comment_id}",
                        json={"content": content}, headers=_headers())
    return _handle_response(resp)


def delete_comment(comment_id: str) -> dict | None:
    resp = requests.delete(f"{API_BASE}/tasks/comments/{comment_id}", headers=_headers())
    return _handle_response(resp)


# ─── Attachments ─────────────────────────────────────────────────────────


def upload_attachment(task_id: str, file) -> dict | None:
    resp = requests.post(
        f"{API_BASE}/tasks/{task_id}/attachments",
        files={"file": (file.name, file.getvalue(), file.type)},
        headers=_headers(),
    )
    return _handle_response(resp, 201)


def list_attachments(task_id: str) -> list | None:
    resp = requests.get(f"{API_BASE}/tasks/{task_id}/attachments", headers=_headers())
    return _handle_response(resp)


def delete_attachment(attachment_id: str) -> dict | None:
    resp = requests.delete(f"{API_BASE}/tasks/attachments/{attachment_id}", headers=_headers())
    return _handle_response(resp)


def download_attachment(attachment_id: str) -> bytes | None:
    resp = requests.get(f"{API_BASE}/tasks/attachments/{attachment_id}/download", headers=_headers())
    if resp.status_code == 200:
        return resp.content
    return None


# ─── Teams ───────────────────────────────────────────────────────────────


def create_team(name: str, description: str | None = None) -> dict | None:
    payload: dict = {"name": name}
    if description:
        payload["description"] = description
    resp = requests.post(f"{API_BASE}/teams/", json=payload, headers=_headers())
    return _handle_response(resp, 201)


def list_teams() -> dict | None:
    resp = requests.get(f"{API_BASE}/teams/", headers=_headers())
    return _handle_response(resp)


def get_team(team_id: str) -> dict | None:
    resp = requests.get(f"{API_BASE}/teams/{team_id}", headers=_headers())
    return _handle_response(resp)


def update_team(team_id: str, **kwargs) -> dict | None:
    resp = requests.put(f"{API_BASE}/teams/{team_id}", json=kwargs, headers=_headers())
    return _handle_response(resp)


def delete_team(team_id: str) -> dict | None:
    resp = requests.delete(f"{API_BASE}/teams/{team_id}", headers=_headers())
    return _handle_response(resp)


def add_team_member(team_id: str, user_id: str, role: str = "member") -> dict | None:
    resp = requests.post(f"{API_BASE}/teams/{team_id}/members",
                         json={"user_id": user_id, "role": role}, headers=_headers())
    return _handle_response(resp, 201)


def remove_team_member(team_id: str, user_id: str) -> dict | None:
    resp = requests.delete(f"{API_BASE}/teams/{team_id}/members/{user_id}", headers=_headers())
    return _handle_response(resp)


def get_team_tasks(team_id: str) -> list | None:
    resp = requests.get(f"{API_BASE}/teams/{team_id}/tasks", headers=_headers())
    return _handle_response(resp)


# ─── Notifications ───────────────────────────────────────────────────────


def list_notifications() -> dict | None:
    resp = requests.get(f"{API_BASE}/notifications/", headers=_headers())
    return _handle_response(resp)


def mark_notification_read(notification_id: str) -> dict | None:
    resp = requests.patch(f"{API_BASE}/notifications/{notification_id}/read", headers=_headers())
    return _handle_response(resp)


def mark_all_notifications_read() -> dict | None:
    resp = requests.post(f"{API_BASE}/notifications/read-all", headers=_headers())
    return _handle_response(resp)


# ─── AI ──────────────────────────────────────────────────────────────────


def ai_generate_description(title: str, context: str | None = None) -> dict | None:
    payload: dict = {"title": title}
    if context:
        payload["context"] = context
    resp = requests.post(f"{API_BASE}/ai/generate-description", json=payload, headers=_headers())
    return _handle_response(resp)


def ai_summarize_tasks(task_ids: list[str]) -> dict | None:
    resp = requests.post(f"{API_BASE}/ai/summarize-tasks",
                         json={"task_ids": task_ids}, headers=_headers())
    return _handle_response(resp)
