"""Tasks page -- full CRUD, filtering, task detail view with comments/attachments."""

from datetime import datetime, date

import streamlit as st
import api_client


def _format_date(dt_str: str | None) -> str:
    if not dt_str:
        return "--"
    try:
        return dt_str[:10]
    except Exception:
        return str(dt_str)


def _status_badge(status: str) -> str:
    return {"open": "[ ] Open", "in_progress": "[~] In Progress", "completed": "[x] Completed"}.get(status, status)


def _priority_badge(priority: str) -> str:
    return {"high": "HIGH", "medium": "MED", "low": "LOW"}.get(priority, priority)


def render():
    st.header("Tasks")

    # Check if we're viewing a specific task
    if st.session_state.get("view_task_id"):
        _render_task_detail(st.session_state["view_task_id"])
        return

    # ─── Top Actions ─────────────────────────────────────────────────
    col_create, col_refresh = st.columns([1, 5])
    with col_create:
        if st.button("+ New Task", use_container_width=True):
            st.session_state["show_create_task"] = True

    # ─── Create Task Form ────────────────────────────────────────────
    if st.session_state.get("show_create_task"):
        _render_create_form()

    st.divider()

    # ─── Filters ─────────────────────────────────────────────────────
    with st.expander("Filters & Search", expanded=False):
        fc1, fc2, fc3, fc4 = st.columns(4)
        with fc1:
            filter_status = st.selectbox("Status", ["All", "open", "in_progress", "completed"], key="filter_status")
        with fc2:
            filter_priority = st.selectbox("Priority", ["All", "low", "medium", "high"], key="filter_priority")
        with fc3:
            sort_by = st.selectbox("Sort By", ["created_at", "updated_at", "due_date", "title", "priority", "status"])
        with fc4:
            sort_order = st.selectbox("Order", ["desc", "asc"])

        search = st.text_input("Search by title/description", key="task_search")

    # ─── Fetch & Display Tasks ───────────────────────────────────────
    page = st.session_state.get("task_page", 1)
    data = api_client.list_tasks(
        status=filter_status if filter_status != "All" else None,
        priority=filter_priority if filter_priority != "All" else None,
        search=search if search else None,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=15,
    )

    if not data or not data.get("items"):
        st.info("No tasks found matching your filters.")
        return

    tasks = data["items"]
    total_pages = data.get("total_pages", 1)

    # Table header
    hc1, hc2, hc3, hc4, hc5, hc6 = st.columns([3, 1.5, 1, 1.5, 1.5, 1])
    hc1.write("**Title**")
    hc2.write("**Status**")
    hc3.write("**Priority**")
    hc4.write("**Due Date**")
    hc5.write("**Created**")
    hc6.write("**Actions**")

    for task in tasks:
        c1, c2, c3, c4, c5, c6 = st.columns([3, 1.5, 1, 1.5, 1.5, 1])
        c1.write(f"**{task['title']}**")
        c2.write(_status_badge(task["status"]))
        c3.write(_priority_badge(task["priority"]))
        c4.write(_format_date(task.get("due_date")))
        c5.write(_format_date(task.get("created_at")))
        if c6.button("View", key=f"view_{task['id']}"):
            st.session_state["view_task_id"] = task["id"]
            st.rerun()

    # Pagination
    st.divider()
    pc1, pc2, pc3 = st.columns([1, 2, 1])
    with pc1:
        if page > 1:
            if st.button("< Previous"):
                st.session_state["task_page"] = page - 1
                st.rerun()
    with pc2:
        st.write(f"Page {page} of {total_pages} ({data.get('total', 0)} tasks)")
    with pc3:
        if page < total_pages:
            if st.button("Next >"):
                st.session_state["task_page"] = page + 1
                st.rerun()


def _render_create_form():
    """Render the task creation form."""
    with st.form("create_task_form"):
        st.subheader("Create New Task")
        title = st.text_input("Title", max_chars=255)
        description = st.text_area("Description", max_chars=5000)
        c1, c2 = st.columns(2)
        with c1:
            priority = st.selectbox("Priority", ["medium", "low", "high"])
        with c2:
            due = st.date_input("Due Date (optional)", value=None, min_value=date.today())

        # AI Description Generation
        st.divider()
        ai_context = st.text_input("AI Context (optional) -- provide context for AI-generated description",
                                   max_chars=1000, key="ai_ctx_create")

        col_submit, col_ai, col_cancel = st.columns(3)
        submitted = col_submit.form_submit_button("Create Task", use_container_width=True)
        ai_gen = col_ai.form_submit_button("Generate Description with AI", use_container_width=True)
        cancel = col_cancel.form_submit_button("Cancel", use_container_width=True)

        if cancel:
            st.session_state["show_create_task"] = False
            st.rerun()

        if ai_gen and title:
            result = api_client.ai_generate_description(title, ai_context if ai_context else None)
            if result:
                st.session_state["ai_generated_desc"] = result["generated_description"]
                st.info(f"Generated description: {result['generated_description']}")

        if submitted:
            if not title:
                st.error("Title is required.")
            else:
                due_str = due.isoformat() + "T00:00:00Z" if due else None
                desc = description or st.session_state.get("ai_generated_desc")
                result = api_client.create_task(title=title, description=desc, priority=priority, due_date=due_str)
                if result:
                    st.success(f"Task '{title}' created!")
                    st.session_state["show_create_task"] = False
                    st.session_state.pop("ai_generated_desc", None)
                    st.rerun()


def _render_task_detail(task_id: str):
    """Render a single task's detail view with comments and attachments."""
    if st.button("< Back to Tasks"):
        st.session_state.pop("view_task_id", None)
        st.rerun()

    task = api_client.get_task(task_id)
    if not task:
        st.error("Task not found.")
        return

    current_user = st.session_state.get("user", {})
    is_creator = task.get("creator_id") == current_user.get("id")
    is_assignee = task.get("assignee_id") == current_user.get("id")

    # ─── Task Header ────────────────────────────────────────────────
    st.subheader(task["title"])
    c1, c2, c3 = st.columns(3)
    c1.write(f"**Status:** {_status_badge(task['status'])}")
    c2.write(f"**Priority:** {_priority_badge(task['priority'])}")
    c3.write(f"**Due:** {_format_date(task.get('due_date'))}")

    if task.get("description"):
        st.write(task["description"])

    st.caption(
        f"Created by: {task.get('creator', {}).get('full_name', task.get('creator_id', '?'))} | "
        f"Assigned to: {task.get('assignee', {}).get('full_name', 'Unassigned') if task.get('assignee') else 'Unassigned'} | "
        f"Created: {_format_date(task.get('created_at'))}"
    )

    # ─── Quick Actions ───────────────────────────────────────────────
    st.divider()
    ac1, ac2, ac3, ac4 = st.columns(4)

    if is_creator or is_assignee:
        with ac1:
            new_status = st.selectbox(
                "Update Status",
                ["open", "in_progress", "completed"],
                index=["open", "in_progress", "completed"].index(task["status"]),
                key="detail_status",
            )
            if new_status != task["status"]:
                if st.button("Update Status"):
                    result = api_client.update_task_status(task_id, new_status)
                    if result:
                        st.success("Status updated!")
                        st.rerun()

    if is_creator:
        with ac2:
            assign_id = st.text_input("Assign to (User ID)", value=task.get("assignee_id") or "", key="assign_input")
            if st.button("Assign"):
                api_client.assign_task(task_id, assign_id if assign_id else None)
                st.rerun()

        with ac3:
            if st.button("Delete Task", type="secondary"):
                result = api_client.delete_task(task_id)
                if result:
                    st.success("Task deleted.")
                    st.session_state.pop("view_task_id", None)
                    st.rerun()

    # ─── Edit Task (creator only) ────────────────────────────────────
    if is_creator:
        with st.expander("Edit Task"):
            with st.form("edit_task_form"):
                new_title = st.text_input("Title", value=task["title"])
                new_desc = st.text_area("Description", value=task.get("description") or "")
                ec1, ec2 = st.columns(2)
                with ec1:
                    new_priority = st.selectbox(
                        "Priority", ["low", "medium", "high"],
                        index=["low", "medium", "high"].index(task["priority"]),
                    )
                with ec2:
                    current_due = None
                    if task.get("due_date"):
                        try:
                            current_due = datetime.fromisoformat(task["due_date"].replace("Z", "+00:00")).date()
                        except Exception:
                            current_due = None
                    new_due = st.date_input("Due Date", value=current_due)

                if st.form_submit_button("Save Changes"):
                    updates = {}
                    if new_title != task["title"]:
                        updates["title"] = new_title
                    if new_desc != (task.get("description") or ""):
                        updates["description"] = new_desc
                    if new_priority != task["priority"]:
                        updates["priority"] = new_priority
                    if new_due and str(new_due) != _format_date(task.get("due_date")):
                        updates["due_date"] = new_due.isoformat() + "T00:00:00Z"
                    if updates:
                        result = api_client.update_task(task_id, **updates)
                        if result:
                            st.success("Task updated!")
                            st.rerun()
                    else:
                        st.info("No changes to save.")

    # ─── Comments ────────────────────────────────────────────────────
    st.divider()
    st.subheader("Comments")

    comments = api_client.list_comments(task_id)
    if comments:
        for comment in comments:
            author = comment.get("user", {})
            author_name = author.get("full_name", "Unknown") if author else "Unknown"
            with st.container():
                st.markdown(f"**{author_name}** -- {_format_date(comment.get('created_at'))}")
                st.write(comment["content"])
                if comment.get("user_id") == current_user.get("id"):
                    if st.button("Delete", key=f"del_comment_{comment['id']}"):
                        api_client.delete_comment(comment["id"])
                        st.rerun()
                st.divider()
    else:
        st.caption("No comments yet.")

    # Add comment
    with st.form("add_comment_form"):
        new_comment = st.text_area("Add a comment", max_chars=5000, key="new_comment_input")
        if st.form_submit_button("Post Comment"):
            if new_comment:
                result = api_client.create_comment(task_id, new_comment)
                if result:
                    st.success("Comment added!")
                    st.rerun()
            else:
                st.warning("Comment cannot be empty.")

    # ─── Attachments ─────────────────────────────────────────────────
    st.divider()
    st.subheader("Attachments")

    attachments = api_client.list_attachments(task_id)
    if attachments:
        for att in attachments:
            ac1, ac2, ac3, ac4 = st.columns([3, 1.5, 1, 1])
            ac1.write(f"**{att['filename']}**")
            ac2.write(f"{att.get('content_type', 'unknown')}")
            file_bytes = None
            if ac3.button("Download", key=f"dl_{att['id']}"):
                file_bytes = api_client.download_attachment(att["id"])
                if file_bytes:
                    st.download_button(
                        "Save File", data=file_bytes, file_name=att["filename"],
                        key=f"save_{att['id']}",
                    )
            if att.get("uploaded_by") == current_user.get("id"):
                if ac4.button("Delete", key=f"del_att_{att['id']}"):
                    api_client.delete_attachment(att["id"])
                    st.rerun()
    else:
        st.caption("No attachments yet.")

    # Upload attachment
    uploaded_file = st.file_uploader("Upload Attachment", key="att_upload")
    if uploaded_file:
        if st.button("Upload"):
            result = api_client.upload_attachment(task_id, uploaded_file)
            if result:
                st.success(f"Uploaded {uploaded_file.name}!")
                st.rerun()
