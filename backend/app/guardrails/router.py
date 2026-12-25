from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth.dependencies import get_current_user
from app.guardrails.service import (
    evaluate_input,
    integration_status,
    pii_report,
    validate_output,
)
from app.models.auth import User

router = APIRouter(prefix="/api/v1/guardrails", tags=["safety guardrails"])


class GuardrailProbeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


@router.get("/status")
def status(user: User = Depends(get_current_user)) -> dict:
    del user
    return integration_status()


@router.post("/input")
def input_probe(
    request: GuardrailProbeRequest,
    user: User = Depends(get_current_user),
) -> dict:
    del user
    return evaluate_input(request.text)


@router.post("/pii")
def pii_probe(
    request: GuardrailProbeRequest,
    user: User = Depends(get_current_user),
) -> dict:
    del user
    return pii_report(request.text)


@router.post("/output")
def output_probe(
    request: GuardrailProbeRequest,
    user: User = Depends(get_current_user),
) -> dict:
    del user
    return validate_output(request.text)
