"""Teams page -- team CRUD, member management, team tasks view."""

import streamlit as st
import api_client


def render():
    st.header("Teams")

    col_create, _ = st.columns([1, 5])
    with col_create:
        if st.button("+ New Team", use_container_width=True):
            st.session_state["show_create_team"] = True

    # ─── Create Team Form ────────────────────────────────────────────
    if st.session_state.get("show_create_team"):
        with st.form("create_team_form"):
            st.subheader("Create New Team")
            name = st.text_input("Team Name", max_chars=100)
            description = st.text_area("Description (optional)", max_chars=2000)

            c1, c2 = st.columns(2)
            submitted = c1.form_submit_button("Create Team", use_container_width=True)
            cancel = c2.form_submit_button("Cancel", use_container_width=True)

            if cancel:
                st.session_state["show_create_team"] = False
                st.rerun()

            if submitted:
                if not name:
                    st.error("Team name is required.")
                else:
                    result = api_client.create_team(name, description if description else None)
                    if result:
                        st.success(f"Team '{name}' created!")
                        st.session_state["show_create_team"] = False
                        st.rerun()

    st.divider()

    # ─── Check if viewing a specific team ────────────────────────────
    if st.session_state.get("view_team_id"):
        _render_team_detail(st.session_state["view_team_id"])
        return

    # ─── List Teams ──────────────────────────────────────────────────
    data = api_client.list_teams()
    if not data or not data.get("items"):
        st.info("You are not a member of any teams yet. Create one above!")
        return

    teams = data["items"]
    st.write(f"**{data.get('total', len(teams))}** teams")

    for team in teams:
        col_name, col_desc, col_action = st.columns([2, 3, 1])
        col_name.write(f"**{team['name']}**")
        col_desc.write(team.get("description") or "--")
        if col_action.button("View", key=f"view_team_{team['id']}"):
            st.session_state["view_team_id"] = team["id"]
            st.rerun()


def _render_team_detail(team_id: str):
    """Render a single team's detail view."""
    if st.button("< Back to Teams"):
        st.session_state.pop("view_team_id", None)
        st.rerun()

    team = api_client.get_team(team_id)
    if not team:
        st.error("Team not found.")
        return

    current_user = st.session_state.get("user", {})
    is_owner = team.get("owner_id") == current_user.get("id")

    # Check if current user is admin
    is_admin = False
    members = team.get("members", [])
    for m in members:
        if m.get("user_id") == current_user.get("id") and m.get("role") == "admin":
            is_admin = True
            break
    can_manage = is_owner or is_admin

    # ─── Team Header ────────────────────────────────────────────────
    st.subheader(team["name"])
    if team.get("description"):
        st.write(team["description"])

    owner = team.get("owner", {})
    st.caption(f"Owner: {owner.get('full_name', team.get('owner_id', '?'))} | Created: {team.get('created_at', '')[:10]}")

    # ─── Team Actions ────────────────────────────────────────────────
    if can_manage:
        with st.expander("Team Settings"):
            with st.form("edit_team_form"):
                new_name = st.text_input("Team Name", value=team["name"])
                new_desc = st.text_area("Description", value=team.get("description") or "")
                if st.form_submit_button("Save Changes"):
                    updates = {}
                    if new_name != team["name"]:
                        updates["name"] = new_name
                    if new_desc != (team.get("description") or ""):
                        updates["description"] = new_desc
                    if updates:
                        result = api_client.update_team(team_id, **updates)
                        if result:
                            st.success("Team updated!")
                            st.rerun()

            if is_owner:
                st.divider()
                if st.button("Delete Team", type="secondary"):
                    result = api_client.delete_team(team_id)
                    if result:
                        st.success("Team deleted.")
                        st.session_state.pop("view_team_id", None)
                        st.rerun()

    # ─── Members ─────────────────────────────────────────────────────
    st.divider()
    st.subheader("Members")

    if members:
        for member in members:
            user_info = member.get("user", {})
            mc1, mc2, mc3, mc4 = st.columns([3, 2, 1, 1])
            mc1.write(f"**{user_info.get('full_name', 'Unknown')}** (@{user_info.get('username', '?')})")
            mc2.write(f"Role: **{member.get('role', 'member').title()}**")
            mc3.write(f"Joined: {member.get('joined_at', '')[:10]}")
            if can_manage and member.get("user_id") != current_user.get("id"):
                if mc4.button("Remove", key=f"rm_member_{member.get('user_id')}"):
                    api_client.remove_team_member(team_id, member["user_id"])
                    st.rerun()
    else:
        st.caption("No members found.")

    # Add member (owner/admin only)
    if can_manage:
        with st.form("add_member_form"):
            st.write("**Add Member**")
            mc1, mc2 = st.columns(2)
            with mc1:
                user_id_input = st.text_input("User ID", placeholder="Enter the user's UUID")
            with mc2:
                role = st.selectbox("Role", ["member", "admin"])
            if st.form_submit_button("Add Member"):
                if user_id_input:
                    result = api_client.add_team_member(team_id, user_id_input, role)
                    if result:
                        st.success("Member added!")
                        st.rerun()
                else:
                    st.warning("Please enter a User ID.")

    # ─── Team Tasks ──────────────────────────────────────────────────
    st.divider()
    st.subheader("Team Tasks")

    team_tasks = api_client.get_team_tasks(team_id)
    if team_tasks:
        for task in team_tasks:
            tc1, tc2, tc3 = st.columns([3, 1, 1])
            tc1.write(f"**{task['title']}**")
            tc2.write(task["status"].replace("_", " ").title())
            tc3.write(task["priority"].upper())
    else:
        st.caption("No tasks assigned to this team yet.")
