from sqlalchemy import select
from sqlalchemy.orm import Session

from app.credentials.encryption import decrypt_api_key
from app.llm.openai_compatible import OpenAICompatibleClient
from app.llm.registry import get_provider
from app.models.provider import ProviderCredential


def get_llm_client(db: Session, user_id: str):
    credential = db.scalar(
        select(ProviderCredential)
        .where(
            ProviderCredential.user_id == user_id,
            ProviderCredential.is_default.is_(True),
        )
        .order_by(ProviderCredential.updated_at.desc())
    )

    if credential is None:
        credential = db.scalar(
            select(ProviderCredential)
            .where(ProviderCredential.user_id == user_id)
            .order_by(ProviderCredential.updated_at.desc())
        )

    if credential is None:
        return None

    definition = get_provider(credential.provider)
    return OpenAICompatibleClient(
        api_key=decrypt_api_key(credential.encrypted_api_key),
        model=credential.model,
        endpoint=definition.endpoint,
        provider=definition.name,
        extra_headers=dict(definition.extra_headers),
    )
