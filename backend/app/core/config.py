from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "CommerceOpsAI"
    app_secret: str = Field(default="change-me-in-production", min_length=16)
    api_base_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:5173"

    database_url: str = "sqlite:///./commerceops.db"
    redis_url: str = "redis://localhost:6379/0"

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_timeout_seconds: float = 60
    groq_max_retries: int = 2

    auth_access_token_ttl_minutes: int = 30
    auth_refresh_token_ttl_days: int = 7
    jwt_secret: str = Field(default="change-me-in-production", min_length=16)

    credential_master_key_id: str = "local-development"
    credential_data_key_cache_ttl_seconds: int = 300

    langsmith_tracing: bool = True
    langsmith_api_key: str = ""
    langsmith_project: str = "commerceops-ai"
    phoenix_collector_endpoint: str = "http://localhost:6006"

    allow_self_approval: bool = False

    aws_region: str = "us-east-1"

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
