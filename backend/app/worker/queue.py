import json
import time
from typing import Any
from uuid import uuid4

from redis import Redis


class InMemoryJobQueue:
    def __init__(self) -> None:
        self._queue: list[dict[str, Any]] = []
        self._status: dict[str, dict[str, Any]] = {}
        self._dead: list[dict[str, Any]] = []

    def enqueue(self, job: dict[str, Any]) -> str:
        job_id = str(uuid4())
        self._queue.append({"id": job_id, **job})
        self._status[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "attempt": 0,
            "created_at": time.time(),
            "updated_at": time.time(),
            "error": None,
            "user_id": job.get("user_id"),
        }
        return job_id

    def dequeue(self) -> dict[str, Any] | None:
        if not self._queue:
            return None
        job = self._queue.pop(0)
        job["attempt"] = int(job.get("attempt", 0)) + 1
        self.set_status(job["id"], "running", attempt=job["attempt"])
        return job

    def set_status(
        self,
        job_id: str,
        status: str,
        **values: Any,
    ) -> dict[str, Any]:
        current = self._status.setdefault(job_id, {"job_id": job_id})
        current.update({"status": status, "updated_at": time.time(), **values})
        return current.copy()

    def get_status(self, job_id: str) -> dict[str, Any] | None:
        current = self._status.get(job_id)
        return current.copy() if current else None

    def retry(self, job: dict[str, Any], max_attempts: int) -> bool:
        attempt = int(job.get("attempt", 1))
        if attempt >= max_attempts:
            self.dead_letter(job)
            return False

        retry_job = dict(job)
        retry_job["attempt"] = attempt
        self._queue.append(retry_job)
        self.set_status(job["id"], "queued", attempt=attempt)
        return True

    def dead_letter(self, job: dict[str, Any]) -> None:
        self._dead.append(job)
        self.set_status(job["id"], "dead_letter", attempt=job.get("attempt", 1))


class RedisJobQueue:
    def __init__(self, redis_url: str) -> None:
        self._redis = Redis.from_url(redis_url, decode_responses=True)
        self.queue_key = "commerceops:jobs:queue"
        self.dead_key = "commerceops:jobs:dead"

    def ping(self) -> bool:
        try:
            return bool(self._redis.ping())
        except Exception:
            return False

    def enqueue(self, job: dict[str, Any]) -> str:
        job_id = str(uuid4())
        status = {
            "job_id": job_id,
            "status": "queued",
            "attempt": 0,
            "created_at": time.time(),
            "updated_at": time.time(),
            "error": None,
        }
        queue_job = {"id": job_id, **job}
        self._redis.rpush(self.queue_key, json.dumps(queue_job))
        status.update({"user_id": job.get("user_id")})
        status.pop("status", None)
        status.pop("job_id", None)
        self.set_status(job_id, "queued", **status)
        return job_id

    def dequeue(self) -> dict[str, Any] | None:
        value = self._redis.lpop(self.queue_key)
        if value is None:
            return None
        job = json.loads(value)
        job["attempt"] = int(job.get("attempt", 0)) + 1
        self.set_status(job["id"], "running", attempt=job["attempt"])
        return job

    def set_status(self, job_id: str, status: str, **values: Any) -> dict[str, Any]:
        key = f"commerceops:jobs:status:{job_id}"
        current = self.get_status(job_id) or {"job_id": job_id}
        current.update({"status": status, "updated_at": time.time(), **values})
        self._redis.set(key, json.dumps(current), ex=86400)
        return current

    def get_status(self, job_id: str) -> dict[str, Any] | None:
        value = self._redis.get(f"commerceops:jobs:status:{job_id}")
        return json.loads(value) if value else None

    def retry(self, job: dict[str, Any], max_attempts: int) -> bool:
        attempt = int(job.get("attempt", 1))
        if attempt >= max_attempts:
            self.dead_letter(job)
            return False

        retry_job = dict(job)
        retry_job["attempt"] = attempt
        self._redis.rpush(self.queue_key, json.dumps(retry_job))
        self.set_status(job["id"], "queued", attempt=attempt)
        return True

    def dead_letter(self, job: dict[str, Any]) -> None:
        self._redis.rpush(self.dead_key, json.dumps(job))
        self.set_status(job["id"], "dead_letter", attempt=job.get("attempt", 1))


class HybridJobQueue:
    def __init__(self, redis_url: str) -> None:
        redis_queue = RedisJobQueue(redis_url)
        self._redis = redis_queue if redis_queue.ping() else None
        self._memory = InMemoryJobQueue()

    @property
    def backend(self) -> str:
        return "redis" if self._redis else "memory"

    def enqueue(self, job: dict[str, Any]) -> str:
        queue = self._redis or self._memory
        return queue.enqueue(job)

    def dequeue(self) -> dict[str, Any] | None:
        queue = self._redis or self._memory
        return queue.dequeue()

    def set_status(self, job_id: str, status: str, **values: Any) -> dict[str, Any]:
        queue = self._redis or self._memory
        return queue.set_status(job_id, status, **values)

    def get_status(self, job_id: str) -> dict[str, Any] | None:
        queue = self._redis or self._memory
        return queue.get_status(job_id)

    def retry(self, job: dict[str, Any], max_attempts: int) -> bool:
        queue = self._redis or self._memory
        return queue.retry(job, max_attempts)

    def dead_letter(self, job: dict[str, Any]) -> None:
        queue = self._redis or self._memory
        queue.dead_letter(job)
