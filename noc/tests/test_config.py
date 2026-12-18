import pytest
from pydantic import ValidationError

from core.config import Settings


def test_wrong_type_stops_with_clear_error(monkeypatch):
    monkeypatch.setenv("WARNING_PERCENT", "eighty")
    with pytest.raises(ValidationError):
        Settings()


def test_true_and_false_are_read_correctly(monkeypatch):
    monkeypatch.setenv("SESSION_HTTPS_ONLY", "false")
    assert Settings().session_https_only is False
    monkeypatch.setenv("SESSION_HTTPS_ONLY", "true")
    assert Settings().session_https_only is True


def test_secrets_are_hidden_when_printed():
    settings = Settings()
    assert "test-api-key" not in repr(settings)
    assert "test-session-secret" not in str(settings)
    assert settings.api_key.get_secret_value() == "test-api-key"


def test_environment_wins_over_env_file():
    # conftest.py sets API_KEY in the environment; the real .env must not win.
    assert Settings().api_key.get_secret_value() == "test-api-key"
    