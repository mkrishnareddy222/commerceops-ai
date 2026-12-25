from app.core.config import get_settings


def test_settings_load_development_defaults() -> None:
    settings = get_settings()

    assert settings.app_name == "CommerceOpsAI"
    assert settings.app_env == "development"
    assert settings.database_url.startswith("sqlite")
    assert isinstance(settings.cors_origin_list, list)
