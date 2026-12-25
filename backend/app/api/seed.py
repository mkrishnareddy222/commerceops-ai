from fastapi import APIRouter

from scripts.preflight import run_preflight

router = APIRouter(prefix="/api/v1/seed", tags=["seed and preflight"])


@router.get("/status")
def seed_status() -> dict:
    return run_preflight()
