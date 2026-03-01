"""TaskMaster Streamlit Frontend -- Main entry point with authentication."""

import sys
from pathlib import Path

import streamlit as st

# Add the frontend directory to the Python path so pages can import api_client
sys.path.insert(0, str(Path(__file__).parent))

import api_client

st.set_page_config(
    page_title="TaskMaster",
    page_icon="<Task_Icon>",
    layout="wide",
    initial_sidebar_state="expanded",
)


def auth_page():
    """Display login/register forms when user is not authenticated."""
    st.title("TaskMaster")
    st.caption("Task tracking and team collaboration platform")

    tab_login, tab_register = st.tabs(["Login", "Register"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email", placeholder="you@example.com")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", use_container_width=True)

            if submitted:
                if not email or not password:
                    st.error("Please fill in all fields.")
                else:
                    result = api_client.login(email, password)
                    if result:
                        st.session_state["access_token"] = result["access_token"]
                        st.session_state["refresh_token"] = result["refresh_token"]
                        # Fetch user profile
                        user = api_client.get_me()
                        if user:
                            st.session_state["user"] = user
                        st.rerun()

    with tab_register:
        with st.form("register_form"):
            reg_email = st.text_input("Email", placeholder="you@example.com", key="reg_email")
            reg_username = st.text_input("Username", placeholder="johndoe", key="reg_username")
            reg_fullname = st.text_input("Full Name", placeholder="John Doe", key="reg_fullname")
            reg_password = st.text_input("Password", type="password", key="reg_password")
            reg_confirm = st.text_input("Confirm Password", type="password", key="reg_confirm")
            submitted = st.form_submit_button("Create Account", use_container_width=True)

            if submitted:
                if not all([reg_email, reg_username, reg_fullname, reg_password]):
                    st.error("Please fill in all fields.")
                elif reg_password != reg_confirm:
                    st.error("Passwords do not match.")
                elif len(reg_password) < 8:
                    st.error("Password must be at least 8 characters.")
                else:
                    result = api_client.register(reg_email, reg_username, reg_fullname, reg_password)
                    if result:
                        st.success("Account created! Please log in.")


def main_app():
    """Main application after authentication -- sidebar navigation + page routing."""
    user = st.session_state.get("user", {})

    # Sidebar
    with st.sidebar:
        st.title("TaskMaster")
        st.divider()
        st.write(f"**{user.get('full_name', 'User')}**")
        st.caption(f"@{user.get('username', '')}")
        st.divider()

        page = st.radio(
            "Navigation",
            ["Dashboard", "Tasks", "Teams", "Notifications", "AI Tools", "Profile"],
            label_visibility="collapsed",
        )

        st.divider()
        if st.button("Logout", use_container_width=True):
            api_client.logout()
            st.rerun()

    # Page routing
    if page == "Dashboard":
        from pages import dashboard
        dashboard.render()
    elif page == "Tasks":
        from pages import tasks
        tasks.render()
    elif page == "Teams":
        from pages import teams
        teams.render()
    elif page == "Notifications":
        from pages import notifications
        notifications.render()
    elif page == "AI Tools":
        from pages import ai_tools
        ai_tools.render()
    elif page == "Profile":
        from pages import profile
        profile.render()


# ─── Entry Point ─────────────────────────────────────────────────────────

if st.session_state.get("access_token"):
    # Make sure we have user info
    if not st.session_state.get("user"):
        user = api_client.get_me()
        if user:
            st.session_state["user"] = user
        else:
            st.session_state.clear()
            st.rerun()
    main_app()
else:
    auth_page()
