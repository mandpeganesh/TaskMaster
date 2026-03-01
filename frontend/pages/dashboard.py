"""Dashboard page -- overview of tasks, stats, and recent activity."""

import streamlit as st
import api_client


def render():
    st.header("Dashboard")

    # Fetch task data
    tasks_data = api_client.list_tasks(page_size=100)
    if not tasks_data:
        st.info("No tasks found. Create your first task from the Tasks page!")
        return

    tasks = tasks_data.get("items", [])
    total = tasks_data.get("total", 0)

    # ─── Stats Row ───────────────────────────────────────────────────
    col1, col2, col3, col4 = st.columns(4)

    open_count = sum(1 for t in tasks if t["status"] == "open")
    in_progress_count = sum(1 for t in tasks if t["status"] == "in_progress")
    completed_count = sum(1 for t in tasks if t["status"] == "completed")
    high_priority = sum(1 for t in tasks if t["priority"] == "high")

    col1.metric("Total Tasks", total)
    col2.metric("Open", open_count)
    col3.metric("In Progress", in_progress_count)
    col4.metric("Completed", completed_count)

    st.divider()

    # ─── Task Breakdown ──────────────────────────────────────────────
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("By Status")
        status_data = {
            "Open": open_count,
            "In Progress": in_progress_count,
            "Completed": completed_count,
        }
        for label, count in status_data.items():
            pct = (count / total * 100) if total > 0 else 0
            st.progress(pct / 100, text=f"{label}: {count} ({pct:.0f}%)")

    with col_right:
        st.subheader("By Priority")
        low_count = sum(1 for t in tasks if t["priority"] == "low")
        med_count = sum(1 for t in tasks if t["priority"] == "medium")
        priority_data = {"High": high_priority, "Medium": med_count, "Low": low_count}
        for label, count in priority_data.items():
            pct = (count / total * 100) if total > 0 else 0
            st.progress(pct / 100, text=f"{label}: {count} ({pct:.0f}%)")

    st.divider()

    # ─── Recent Tasks ────────────────────────────────────────────────
    st.subheader("Recent Tasks")
    recent = tasks[:10]

    for task in recent:
        status_icon = {"open": "[ ]", "in_progress": "[~]", "completed": "[x]"}.get(task["status"], "?")
        priority_tag = {"high": "HIGH", "medium": "MED", "low": "LOW"}.get(task["priority"], "")

        col_t, col_s, col_p, col_d = st.columns([4, 1, 1, 2])
        col_t.write(f"{status_icon} **{task['title']}**")
        col_s.write(task["status"].replace("_", " ").title())
        col_p.write(priority_tag)
        col_d.write(task["created_at"][:10] if task.get("created_at") else "")

    # ─── Teams Overview ──────────────────────────────────────────────
    st.divider()
    st.subheader("My Teams")
    teams_data = api_client.list_teams()
    if teams_data and teams_data.get("items"):
        for team in teams_data["items"]:
            st.write(f"- **{team['name']}**" + (f" -- {team.get('description', '')}" if team.get("description") else ""))
    else:
        st.caption("You are not a member of any teams yet.")
