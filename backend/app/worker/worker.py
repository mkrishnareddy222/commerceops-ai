import asyncio

from app.core.config import get_settings
from app.worker.queue import HybridJobQueue


async def process_job(queue: HybridJobQueue, job: dict) -> None:
    job_type = job.get("job_type")

    if job_type == "health_check":
        queue.set_status(
            job["id"],
            "completed",
            attempt=job.get("attempt", 1),
            result={"healthy": True},
            error=None,
        )
        return

    if job_type == "chat":
        await asyncio.sleep(0.1)
        queue.set_status(
            job["id"],
            "completed",
            attempt=job.get("attempt", 1),
            result={"conversation_id": job.get("conversation_id")},
            error=None,
        )
        return

    queue.set_status(
        job["id"],
        "failed",
        attempt=job.get("attempt", 1),
        error="Unsupported job type",
    )


async def run_worker(max_attempts: int = 3, poll_seconds: float = 0.25) -> None:
    queue = HybridJobQueue(get_settings().redis_url)

    while True:
        job = queue.dequeue()
        if job is None:
            await asyncio.sleep(poll_seconds)
            continue

        try:
            await process_job(queue, job)
        except Exception as exc:
            queue.set_status(
                job["id"],
                "failed",
                attempt=job.get("attempt", 1),
                error=str(exc),
            )
            queue.retry(job, max_attempts=max_attempts)


if __name__ == "__main__":
    asyncio.run(run_worker())
