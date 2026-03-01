"""AI service for generating task descriptions and summaries using OpenAI."""

import uuid

from openai import AsyncOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.task import Task


def _get_openai_client() -> AsyncOpenAI:
    """Create an async OpenAI client."""
    if not settings.openai_api_key:
        raise ValueError(
            "OpenAI API key is not configured. Set OPENAI_API_KEY in your environment."
        )
    return AsyncOpenAI(api_key=settings.openai_api_key)


async def generate_task_description(title: str, context: str | None = None) -> str:
    """Generate a detailed task description from a title using OpenAI.

    Args:
        title: The task title.
        context: Optional additional context about the task or project.

    Returns:
        A generated task description string.
    """
    client = _get_openai_client()

    system_prompt = (
        "You are a project management assistant. Given a task title (and optional context), "
        "generate a clear, actionable task description in 2-4 sentences. "
        "Include what needs to be done, any key considerations, and a suggested approach. "
        "Keep the tone professional and concise."
    )

    user_prompt = f"Task title: {title}"
    if context:
        user_prompt += f"\nAdditional context: {context}"

    response = await client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=300,
        temperature=0.7,
    )

    return response.choices[0].message.content or ""


async def summarize_tasks(
    db: AsyncSession, task_ids: list[str], user_id: uuid.UUID
) -> tuple[str, int]:
    """Summarize a list of tasks using OpenAI.

    Fetches the specified tasks from the database and sends them to OpenAI
    for summarization. Only tasks visible to the user (created by or assigned to)
    are included.

    Args:
        db: Database session.
        task_ids: List of task ID strings to summarize.
        user_id: The current user's ID (for access filtering).

    Returns:
        A tuple of (summary_text, task_count).
    """
    # Parse UUIDs
    parsed_ids = []
    for tid in task_ids:
        try:
            parsed_ids.append(uuid.UUID(tid))
        except ValueError:
            continue

    if not parsed_ids:
        raise ValueError("No valid task IDs provided.")

    # Fetch tasks the user has access to (creator or assignee)
    query = (
        select(Task)
        .where(Task.id.in_(parsed_ids))
        .where((Task.creator_id == user_id) | (Task.assignee_id == user_id))
    )
    result = await db.execute(query)
    tasks = result.scalars().all()

    if not tasks:
        raise ValueError("No accessible tasks found for the provided IDs.")

    # Build task descriptions for the prompt
    task_lines = []
    for t in tasks:
        line = f"- [{t.status.value.upper()}] {t.title} (priority: {t.priority.value})"
        if t.description:
            line += f": {t.description[:200]}"
        if t.due_date:
            line += f" (due: {t.due_date.strftime('%Y-%m-%d')})"
        task_lines.append(line)

    task_text = "\n".join(task_lines)

    client = _get_openai_client()

    system_prompt = (
        "You are a project management assistant. Given a list of tasks, provide a concise summary "
        "that includes: overall status overview, key priorities, any overdue or urgent items, "
        "and a brief recommendation. Keep the summary to 3-5 sentences."
    )

    user_prompt = f"Please summarize these {len(tasks)} tasks:\n\n{task_text}"

    response = await client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=500,
        temperature=0.7,
    )

    summary = response.choices[0].message.content or ""
    return summary, len(tasks)
