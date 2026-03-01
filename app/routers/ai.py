"""AI-powered endpoints for task description generation and summarization."""

from fastapi import APIRouter, HTTPException, status

from app.dependencies import CurrentUser, DBSession
from app.schemas.ai import (
    GenerateDescriptionRequest,
    GenerateDescriptionResponse,
    SummarizeTasksRequest,
    SummarizeTasksResponse,
)
from app.services.ai import generate_task_description, summarize_tasks

router = APIRouter(prefix="/api/v1/ai", tags=["AI"])


@router.post(
    "/generate-description",
    response_model=GenerateDescriptionResponse,
    status_code=status.HTTP_200_OK,
)
async def generate_description(
    request: GenerateDescriptionRequest,
    current_user: CurrentUser,
):
    """Generate a task description from a title using AI.

    Requires authentication. Sends the task title (and optional context)
    to OpenAI to produce a clear, actionable task description.
    """
    try:
        description = await generate_task_description(
            title=request.title, context=request.context
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to generate description. Please try again later.",
        )

    return GenerateDescriptionResponse(
        title=request.title,
        generated_description=description,
    )


@router.post(
    "/summarize-tasks",
    response_model=SummarizeTasksResponse,
    status_code=status.HTTP_200_OK,
)
async def summarize_tasks_endpoint(
    request: SummarizeTasksRequest,
    current_user: CurrentUser,
    db: DBSession,
):
    """Summarize a list of tasks using AI.

    Requires authentication. Fetches the specified tasks (only those accessible
    to the current user) and sends them to OpenAI for summarization.
    """
    try:
        summary, task_count = await summarize_tasks(
            db=db, task_ids=request.task_ids, user_id=current_user.id
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to summarize tasks. Please try again later.",
        )

    return SummarizeTasksResponse(summary=summary, task_count=task_count)
