from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_ENV = Path(__file__).resolve().parent.parent.parent / ".env"
BACKEND_ENV = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment or .env file."""

    app_name: str = "DeploySense AI"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    auth_secret_key: str = "deploysense-dev-secret-change-in-prod"
    token_expire_minutes: int = 480
    host: str = "127.0.0.1"
    port: int = 8000
    sandbox_timeout_seconds: int = 4
    readiness_threshold: float = 85.0

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ENV), str(ROOT_ENV)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def llm_mode(self) -> str:
        if self.gemini_api_key.strip():
            return "gemini"
        if self.openai_api_key.strip():
            return "openai"
        return "mock"


_settings_instance: Settings | None = None


def get_settings() -> Settings:
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance
