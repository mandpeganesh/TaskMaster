"""AI Tools page -- generate task descriptions and summarize tasks."""

import streamlit as st
import api_client


def render():
    st.header("AI Tools")
    st.caption("Powered by OpenAI -- generate task descriptions and summarize your tasks.")

    tab_gen, tab_sum = st.tabs(["Generate Description", "Summarize Tasks"])

    # ─── Generate Description Tab ────────────────────────────────────
    with tab_gen:
        st.subheader("Generate Task Description")
        st.write("Enter a task title and optional context to generate an AI-powered description.")

        with st.form("ai_generate_form"):
            title = st.text_input("Task Title", max_chars=255, placeholder="e.g. Implement user authentication")
            context = st.text_area(
                "Additional Context (optional)", max_chars=1000,
                placeholder="e.g. FastAPI project, using JWT, needs registration and login endpoints",
            )
            submitted = st.form_submit_button("Generate Description", use_container_width=True)

            if submitted:
                if not title:
                    st.error("Please provide a task title.")
                else:
                    with st.spinner("Generating description..."):
                        result = api_client.ai_generate_description(title, context if context else None)
                    if result:
                        st.success("Description generated!")
                        st.session_state["ai_last_generated"] = result

        # Show last generated result
        if st.session_state.get("ai_last_generated"):
            result = st.session_state["ai_last_generated"]
            st.divider()
            st.write(f"**Title:** {result['title']}")
            st.info(result["generated_description"])

            # Option to create a task directly from the generated description
            if st.button("Create Task with this Description"):
                task = api_client.create_task(
                    title=result["title"],
                    description=result["generated_description"],
                )
                if task:
                    st.success(f"Task '{result['title']}' created!")
                    st.session_state.pop("ai_last_generated", None)
                    st.rerun()

    # ─── Summarize Tasks Tab ─────────────────────────────────────────
    with tab_sum:
        st.subheader("Summarize Tasks")
        st.write("Select tasks to get an AI-generated summary of their status and priorities.")

        # Fetch user's tasks for selection
        tasks_data = api_client.list_tasks(page_size=100)

        if not tasks_data or not tasks_data.get("items"):
            st.info("No tasks available to summarize.")
        else:
            tasks = tasks_data["items"]
            # Build options for multiselect
            task_options = {f"{t['title']} ({t['status']})" : t["id"] for t in tasks}

            selected_labels = st.multiselect(
                "Select tasks to summarize",
                options=list(task_options.keys()),
                default=None,
            )

            if st.button("Generate Summary", use_container_width=True, disabled=len(selected_labels) == 0):
                selected_ids = [task_options[label] for label in selected_labels]
                with st.spinner("Summarizing tasks..."):
                    result = api_client.ai_summarize_tasks(selected_ids)
                if result:
                    st.success(f"Summary generated for {result['task_count']} tasks!")
                    st.divider()
                    st.info(result["summary"])
