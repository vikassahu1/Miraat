import pytest

from app.llm.fake import KeywordLLM
from app.llm.gemini import GeminiClient


@pytest.fixture
def get_llm_client(backend_main):
    from app.api.deps import get_llm_client

    get_llm_client.cache_clear()
    yield get_llm_client
    get_llm_client.cache_clear()


@pytest.fixture
def settings(backend_main):
    from app.settings import get_settings

    return get_settings()


def test_gemini_is_the_default(get_llm_client):
    assert isinstance(get_llm_client(), GeminiClient)


def test_fake_mode_answers_with_keywords(get_llm_client, settings, monkeypatch):
    monkeypatch.setattr(settings, "llm_mode", "fake")

    assert isinstance(get_llm_client(), KeywordLLM)


def test_fake_mode_is_refused_in_production(get_llm_client, settings, monkeypatch):
    monkeypatch.setattr(settings, "llm_mode", "fake")
    monkeypatch.setattr(settings, "app_env", "production")

    with pytest.raises(RuntimeError, match="not allowed in production"):
        get_llm_client()
