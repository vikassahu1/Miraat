import pytest
from pydantic import SecretStr

from app.observability import tracing
from app.settings import get_settings

SECRET = "zebracorn"


@pytest.mark.parametrize("demo_mode", [False, True])
def test_text_is_sent_only_in_demo_mode(exported, monkeypatch, demo_mode):
    monkeypatch.setattr(get_settings(), "demo_mode", demo_mode)

    with tracing.span("policy", input=SECRET) as span:
        span.update(output=SECRET, metadata={"decision": "Screen"})

    _, sent = exported()
    assert (SECRET in sent) is demo_mode
    assert "Screen" in sent


def test_error_messages_are_not_recorded(exported):
    with pytest.raises(ValueError), tracing.span("policy"):
        raise ValueError(SECRET)

    _, sent = exported()
    assert "ValueError" in sent
    assert SECRET not in sent


@pytest.mark.parametrize("public_key", [None, SecretStr("")])
def test_tracing_does_nothing_without_keys(backend_main, monkeypatch, public_key):
    monkeypatch.setattr(get_settings(), "langfuse_public_key", public_key)
    tracing.get_tracer.cache_clear()

    with tracing.span("policy") as span:
        span.update(output=SECRET)

    assert tracing.get_tracer() is None


def test_error_report_drops_the_request_and_message():
    event = {
        "request": {"data": SECRET, "url": "/api/sessions/1"},
        "exception": {"values": [{"type": "ValueError", "value": SECRET}]},
    }

    assert tracing._without_message(event, {}) == {
        "exception": {"values": [{"type": "ValueError"}]}
    }
