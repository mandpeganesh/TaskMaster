from pydantic import BaseModel, Field


# --- Request Schemas ---


class GenerateDescriptionRequest(BaseModel):
    """Request to generate a task description from a title and optional context."""

    title: str = Field(..., min_length=1, max_length=255, description="Task title to generate a description for")
    context: str | None = Field(
        None,
        max_length=1000,
        description="Optional additional context (e.g. project name, team goals)",
    )


class SummarizeTasksRequest(BaseModel):
    """Request to summarize a list of tasks."""

    task_ids: list[str] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="List of task IDs to summarize",
    )


# --- Response Schemas ---


class GenerateDescriptionResponse(BaseModel):
    """Generated task description."""

    title: str
    generated_description: str


class SummarizeTasksResponse(BaseModel):
    """Summary of the provided tasks."""

    summary: str
    task_count: int
