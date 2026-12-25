from datetime import datetime

from pydantic import BaseModel, Field


class ProviderInfo(BaseModel):
    id: str
    name: str
    models: list[str]
    requires_api_key: bool = True


class ProviderCredentialRequest(BaseModel):
    provider: str = Field(min_length=2, max_length=40)
    model: str = Field(min_length=1, max_length=200)
    api_key: str = Field(min_length=8, max_length=4096)
    label: str = Field(default="", max_length=100)
    is_default: bool = True


class ProviderCredentialResponse(BaseModel):
    id: str
    provider: str
    model: str
    label: str
    is_default: bool
    is_valid: bool
    validated_at: datetime | None
