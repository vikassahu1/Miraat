import pytest

from app.api.deps import get_llm_client
from app.llm.fake import KeywordLLM
from app.llm.gemini import GeminiClient
from app.settings import get_settings


@pytest.fixture(autouse=True)
def fresh_client():
    get_llm_client.cache_clear()
    yield
    get_llm_client.cache_clear()


def test_gemini_is_the_default():
    assert isinstance(get_llm_client(), GeminiClient)


def test_fake_mode_answers_with_keywords(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_mode", "fake")

    assert isinstance(get_llm_client(), KeywordLLM)


def test_fake_mode_is_refused_in_production(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_mode", "fake")
    monkeypatch.setattr(get_settings(), "app_env", "production")

    with pytest.raises(RuntimeError, match="not allowed in production"):
        get_llm_client()
