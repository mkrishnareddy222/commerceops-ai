from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.credentials.encryption import encrypt_api_key
from app.credentials.schemas import (
    ProviderCredentialRequest,
    ProviderCredentialResponse,
    ProviderInfo,
)
from app.db.session import get_db
from app.llm.openai_compatible import OpenAICompatibleClient
from app.llm.registry import PROVIDER_REGISTRY, get_provider
from app.models.auth import User
from app.models.provider import ProviderCredential

router = APIRouter(prefix="/api/v1/providers", tags=["provider credentials"])


def to_response(record: ProviderCredential) -> ProviderCredentialResponse:
    return ProviderCredentialResponse(
        id=record.id,
        provider=record.provider,
        model=record.model,
        label=record.label,
        is_default=record.is_default,
        is_valid=record.is_valid,
        validated_at=record.validated_at,
    )


@router.get("", response_model=list[ProviderInfo])
def list_providers() -> list[ProviderInfo]:
    return [
        ProviderInfo(
            id=definition.id,
            name=definition.name,
            models=list(definition.models),
        )
        for definition in PROVIDER_REGISTRY.values()
    ]


@router.get("/credentials", response_model=list[ProviderCredentialResponse])
def list_credentials(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProviderCredentialResponse]:
    records = db.scalars(
        select(ProviderCredential)
        .where(ProviderCredential.user_id == user.id)
        .order_by(ProviderCredential.updated_at.desc())
    ).all()
    return [to_response(record) for record in records]


@router.post("/{provider}/credential/validate")
async def validate_credential(
    provider: str,
    request: ProviderCredentialRequest,
) -> dict:
    if provider != request.provider:
        raise HTTPException(
            status_code=400,
            detail="Provider path and body do not match",
        )

    definition = get_provider(provider)
    if request.model not in definition.models:
        raise HTTPException(
            status_code=400,
            detail="Model is not supported by this provider",
        )

    client = OpenAICompatibleClient(
        api_key=request.api_key,
        model=request.model,
        endpoint=definition.endpoint,
        provider=definition.name,
        extra_headers=dict(definition.extra_headers),
    )

    try:
        await client.generate(
            [{"role": "user", "content": "Reply with OK."}],
            temperature=0,
            max_tokens=8,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"valid": True}


@router.put("/{provider}/credential", response_model=ProviderCredentialResponse)
async def save_credential(
    provider: str,
    request: ProviderCredentialRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProviderCredentialResponse:
    if provider != request.provider:
        raise HTTPException(
            status_code=400,
            detail="Provider path and body do not match",
        )

    definition = get_provider(provider)
    if request.model not in definition.models:
        raise HTTPException(
            status_code=400,
            detail="Model is not supported by this provider",
        )

    client = OpenAICompatibleClient(
        api_key=request.api_key,
        model=request.model,
        endpoint=definition.endpoint,
        provider=definition.name,
        extra_headers=dict(definition.extra_headers),
    )

    is_valid = True
    try:
        await client.generate(
            [{"role": "user", "content": "Reply with OK."}],
            temperature=0,
            max_tokens=8,
        )
    except RuntimeError:
        is_valid = False

    record = db.scalar(
        select(ProviderCredential).where(
            ProviderCredential.user_id == user.id,
            ProviderCredential.provider == provider,
        )
    )

    if request.is_default:
        db.execute(
            update(ProviderCredential)
            .where(ProviderCredential.user_id == user.id)
            .values(is_default=False)
        )

    if record is None:
        record = ProviderCredential(
            user_id=user.id,
            provider=provider,
            model=request.model,
            encrypted_api_key=encrypt_api_key(request.api_key),
            label=request.label,
            is_default=request.is_default,
            is_valid=is_valid,
            validated_at=datetime.now(UTC) if is_valid else None,
        )
        db.add(record)
    else:
        record.model = request.model
        record.encrypted_api_key = encrypt_api_key(request.api_key)
        record.label = request.label
        record.is_default = request.is_default
        record.is_valid = is_valid
        record.validated_at = datetime.now(UTC) if is_valid else None

    db.commit()
    db.refresh(record)
    return to_response(record)


@router.delete("/{provider}/credential", status_code=204)
def delete_credential(
    provider: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    record = db.scalar(
        select(ProviderCredential).where(
            ProviderCredential.user_id == user.id,
            ProviderCredential.provider == provider,
        )
    )
    if record is not None:
        db.delete(record)
        db.commit()
