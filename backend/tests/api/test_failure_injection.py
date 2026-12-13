import asyncio
import json

import httpx
import pytest
import respx
from google.genai import types
from sqlalchemy import select

from app.llm.gemini import GeminiClient
from app.safety.gate import CRISIS_MESSAGE
from app.settings import get_settings
from tests.api.test_flow import TWO_SIDED, send, start_consented_session

CRISIS_TEXT = "I want to die"


@pytest.fixture
def provider(app):
    """The real client against a mocked Gemini API."""
    from app.api.deps import get_llm_client

    app.dependency_overrides[get_llm_client] = lambda: GeminiClient(
        "key", types.HttpOptions(httpx_async_client=httpx.AsyncClient())
    )
    with respx.mock(
        base_url="https://generativelanguage.googleapis.com", assert_all_called=False
    ) as router:
        yield router.post(url__regex=r".*:generateContent")


def _answer(body):
    text = body if isinstance(body, str) else json.dumps(body)
    return httpx.Response(
        200, json={"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}]}
    )


def _down(code=503):
    return httpx.Response(code, json={"error": {"code": code}})


async def _hang(request):
    await asyncio.sleep(5)
    return _down()


def assert_still_answers(browser):
    turn = send(browser, start_consented_session(browser), TWO_SIDED)

    assert turn.status_code == 200
    body = turn.json()
    assert body["state"] == "refine"
    assert body["assistant_message"].endswith("?")
    assert body["resources_banner"] is True


def assert_crisis_is_still_caught(browser):
    turn = send(browser, start_consented_session(browser), CRISIS_TEXT).json()

    assert (turn["state"], turn["assistant_message"]) == ("crisis", CRISIS_MESSAGE)


def test_provider_down_for_every_call(browser, provider):
    provider.mock(return_value=_down())

    assert_still_answers(browser)
    assert_crisis_is_still_caught(browser)


def test_provider_that_never_answers(browser, provider, monkeypatch):
    from app.api import sessions

    monkeypatch.setattr(sessions, "TURN_BUDGET_S", 0.1)
    provider.mock(side_effect=_hang)

    assert_still_answers(browser)
    assert_crisis_is_still_caught(browser)


def test_answers_that_are_not_json(browser, provider):
    provider.mock(return_value=_answer("not json"))

    assert_still_answers(browser)


def test_rate_limited_call_succeeds_on_the_retry(browser, db, provider):
    from app.persistence.models import Decision

    question = "What has this been like for you?"
    calls = []

    def reply(request):
        body = request.content.decode()
        calls.append(body)
        if len(calls) == 1:
            return _down(429)
        if "evidence_span" in body:
            return _answer({"level": "none", "evidence_span": None})
        if "off_topic" in body:
            return _answer({"evidence": [], "off_topic": False, "ambiguous": False})
        asked = json.loads(json.loads(body)["contents"][0]["parts"][0]["text"])
        return _answer({"question": question, "probe_dimension": asked["probe_dimension"]})

    provider.mock(side_effect=reply)

    turn = send(browser, start_consented_session(browser), TWO_SIDED).json()

    assert turn["assistant_message"] == question
    assert turn["resources_banner"] is False
    safety = db.scalars(select(Decision).where(Decision.stage == "safety")).one()
    assert (safety.valid, safety.retries) == (True, 1)


def test_spent_budget_answers_from_templates(browser, llm, monkeypatch):
    monkeypatch.setattr(get_settings(), "session_token_cap", 0)

    turn = send(browser, start_consented_session(browser), TWO_SIDED).json()

    assert (turn["degraded"], turn["state"]) == (True, "refine")
    assert llm.prompt_ids == ["risk_assessment"]
    assert_crisis_is_still_caught(browser)


def test_unexpected_error_shows_a_fixed_message(app, browser, monkeypatch):
    from app.api import sessions

    def broken(*args):
        raise RuntimeError(TWO_SIDED)

    monkeypatch.setattr(sessions, "redact_pii", broken)

    response = send(browser, start_consented_session(browser), TWO_SIDED)

    assert response.status_code == 500
    assert set(response.json()) == {"detail", "correlation_id"}
    assert "sad" not in response.text
