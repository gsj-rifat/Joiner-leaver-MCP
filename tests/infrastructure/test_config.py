import pytest
from pydantic import SecretStr

from jml_mcp.core.logic.settings_builder import ConfigError
from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import build_llm_client


def make(**env: str) -> Settings:
    return Settings(_env_file=None, **env)  # type: ignore[arg-type]


def test_defaults_are_safe_and_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DRY_RUN", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(name, raising=False)
    settings = make()
    assert settings.dry_run is True
    assert settings.gemini_api_key is None
    assert settings.gemini_model is None


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setenv("GEMINI_MODEL", "some-model")
    settings = make()
    assert settings.dry_run is False
    assert settings.gemini_model == "some-model"


def test_the_api_key_is_never_shown_in_repr_or_str(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-value")
    settings = make()
    assert "super-secret-value" not in repr(settings)
    assert "super-secret-value" not in str(settings)
    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == "super-secret-value"


@pytest.mark.parametrize(
    ("key", "model"),
    [(None, "m"), ("k", None), (None, None)],
    ids=["no-key", "no-model", "neither"],
)
def test_building_the_llm_client_needs_key_and_model(key: str | None, model: str | None) -> None:
    secret = SecretStr(key) if key else None
    settings = Settings.model_construct(gemini_api_key=secret, gemini_model=model)
    with pytest.raises(ConfigError, match="GEMINI"):
        build_llm_client(settings)


def test_a_configured_client_is_built_without_network_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GEMINI_MODEL", "some-model")
    assert build_llm_client(make()).__class__.__name__ == "GeminiClient"
