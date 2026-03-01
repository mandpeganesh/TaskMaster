"""Notifications page -- list, mark read, mark all read."""

import streamlit as st
import api_client


def render():
    st.header("Notifications")

    # Fetch notifications
    data = api_client.list_notifications()
    if not data:
        st.info("No notifications yet.")
        return

    items = data.get("items", [])
    unread = data.get("unread_count", 0)
    total = data.get("total", 0)

    # ─── Header Stats ────────────────────────────────────────────────
    col1, col2, col3 = st.columns([2, 2, 2])
    col1.metric("Total", total)
    col2.metric("Unread", unread)
    if col3.button("Mark All as Read", use_container_width=True, disabled=unread == 0):
        api_client.mark_all_notifications_read()
        st.rerun()

    st.divider()

    if not items:
        st.info("You have no notifications.")
        return

    # ─── Notification List ───────────────────────────────────────────
    for notif in items:
        is_unread = not notif.get("is_read", True)
        marker = "** " if is_unread else ""

        with st.container():
            nc1, nc2, nc3 = st.columns([5, 2, 1])

            with nc1:
                title = notif.get("title", "Notification")
                if is_unread:
                    st.markdown(f"**{title}**")
                else:
                    st.write(title)
                st.caption(notif.get("message", ""))

            with nc2:
                notif_type = notif.get("type", "").replace("_", " ").title()
                created = notif.get("created_at", "")[:10]
                st.caption(f"{notif_type} | {created}")

            with nc3:
                if is_unread:
                    if st.button("Mark Read", key=f"read_{notif['id']}"):
                        api_client.mark_notification_read(notif["id"])
                        st.rerun()
                else:
                    st.caption("Read")

            st.divider()
