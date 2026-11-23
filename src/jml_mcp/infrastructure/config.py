from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration. Real values live in the git-ignored `.env`, never in code."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", frozen=True)

    dry_run: bool = True
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None  # no default: pick a model from the current Gemini docs
    llm_timeout_seconds: float = 60.0
