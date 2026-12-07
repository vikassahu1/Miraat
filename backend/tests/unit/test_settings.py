import pytest
from pydantic import ValidationError

from app.settings import Settings

REQUIRED = {
    "DATABASE_URL": "sqlite://",
    "GOOGLE_API_KEY": "google-key-value",
    "SECRET_KEY": "secret-value",
    "ENCRYPTION_KEY": "encryption-value",
}


@pytest.fixture
def env(monkeypatch):
    for name in [*REQUIRED, "GOOGLE_API_KEY_2", "GOOGLE_API_KEY_3"]:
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


def test_spare_google_keys_follow_the_first(env):
    env.setenv("GOOGLE_API_KEY_2", "spare-key")
    env.setenv("GOOGLE_API_KEY_3", "")

    assert Settings(_env_file=None).google_api_keys == ["google-key-value", "spare-key"]
