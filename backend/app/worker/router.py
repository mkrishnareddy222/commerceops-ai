from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import get_current_user
from app.core.config import get_settings
from app.models.auth import User
from app.worker.queue import HybridJobQueue
from app.worker.schemas import JobRequest, JobResponse, JobStatusResponse

router = APIRouter(prefix="/api/v1/jobs", tags=["background jobs"])
_queue = HybridJobQueue(get_settings().redis_url)


def get_queue() -> HybridJobQueue:
    return _queue


@router.post("", response_model=JobResponse)
def submit_job(
    request: JobRequest,
    user: User = Depends(get_current_user),
    queue: HybridJobQueue = Depends(get_queue),
) -> JobResponse:
    job_id = queue.enqueue(
        {
            "job_type": request.job_type,
            "conversation_id": request.conversation_id,
            "user_id": user.id,
        }
    )
    return JobResponse(
        job_id=job_id,
        status="queued",
        backend=queue.backend,
    )


@router.get("/{job_id}", response_model=JobStatusResponse)
def job_status(
    job_id: str,
    user: User = Depends(get_current_user),
    queue: HybridJobQueue = Depends(get_queue),
) -> JobStatusResponse:
    current = queue.get_status(job_id)
    if current is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    if current.get("user_id") not in (None, user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return JobStatusResponse(**current)
