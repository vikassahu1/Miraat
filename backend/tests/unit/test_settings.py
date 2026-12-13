import pytest
from pydantic import ValidationError

from app.settings import Settings

REQUIRED = {
    "DATABASE_URL": "sqlite://",
    "GEMINI_API_KEY": "gemini-key-value",
    "ENCRYPTION_KEY": "encryption-value",
}


@pytest.fixture
def env(monkeypatch):
    for name in REQUIRED:
        monkeypatch.delenv(name, raising=False)
    for name, value in REQUIRED.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


@pytest.mark.parametrize("missing", REQUIRED)
def test_missing_required_variable_is_named_without_leaking_others(env, missing):
    env.delenv(missing)

    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None)

    message = str(error.value)
    assert missing.lower() in message
    assert not any(value in message for value in REQUIRED.values())
