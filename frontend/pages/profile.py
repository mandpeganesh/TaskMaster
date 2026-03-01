"""Profile page -- view/edit profile, change password."""

import streamlit as st
import api_client


def render():
    st.header("Profile")

    user = st.session_state.get("user", {})
    if not user:
        st.error("Could not load profile.")
        return

    # ─── Profile Info ────────────────────────────────────────────────
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**Full Name:** {user.get('full_name', '--')}")
        st.write(f"**Username:** @{user.get('username', '--')}")
    with col2:
        st.write(f"**Email:** {user.get('email', '--')}")
        st.write(f"**Member since:** {user.get('created_at', '')[:10]}")
        st.write(f"**Status:** {'Active' if user.get('is_active') else 'Inactive'}")

    st.caption(f"User ID: `{user.get('id', '--')}`")

    st.divider()

    # ─── Edit Profile ────────────────────────────────────────────────
    st.subheader("Edit Profile")
    with st.form("edit_profile_form"):
        new_fullname = st.text_input("Full Name", value=user.get("full_name", ""), max_chars=100)
        new_username = st.text_input("Username", value=user.get("username", ""), max_chars=50)
        if st.form_submit_button("Save Changes", use_container_width=True):
            updates_made = False
            fn = new_fullname if new_fullname != user.get("full_name") else None
            un = new_username if new_username != user.get("username") else None
            if fn or un:
                result = api_client.update_profile(full_name=fn, username=un)
                if result:
                    st.session_state["user"] = result
                    st.success("Profile updated!")
                    st.rerun()
            else:
                st.info("No changes to save.")

    st.divider()

    # ─── Change Password ─────────────────────────────────────────────
    st.subheader("Change Password")
    with st.form("change_password_form"):
        current_pw = st.text_input("Current Password", type="password")
        new_pw = st.text_input("New Password", type="password")
        confirm_pw = st.text_input("Confirm New Password", type="password")
        if st.form_submit_button("Change Password", use_container_width=True):
            if not all([current_pw, new_pw, confirm_pw]):
                st.error("Please fill in all fields.")
            elif new_pw != confirm_pw:
                st.error("New passwords do not match.")
            elif len(new_pw) < 8:
                st.error("Password must be at least 8 characters.")
            else:
                result = api_client.change_password(current_pw, new_pw)
                if result:
                    st.success("Password changed successfully!")
