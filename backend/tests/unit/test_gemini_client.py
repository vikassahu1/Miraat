import asyncio
from datetime import UTC, datetime

import httpx
import pytest
import respx
from google.genai import types
from pydantic import BaseModel

from app.llm.client import LLMError, LLMOutputInvalid, LLMTimeout
from app.llm.gemini import GeminiClient
from app.llm.pricing import CHEAP_MODEL, cost_usd


class Mood(BaseModel):
    label: str


@pytest.fixture
def api():
    with respx.mock(
        base_url="https://generativelanguage.googleapis.com", assert_all_called=False
    ) as router:
        yield router


def _route(api):
    return api.post(f"/v1/models/{CHEAP_MODEL}:generateContent")


def _response(text):
    return httpx.Response(
        200,
        json={
            "candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}],
            "usageMetadata": {
                "promptTokenCount": 100,
                "candidatesTokenCount": 20,
                "thoughtsTokenCount": 5,
            },
        },
    )


def _ask(timeout_s=5.0):
    # An httpx client keeps the SDK on the transport that respx can intercept.
    client = GeminiClient("key", types.HttpOptions(httpx_async_client=httpx.AsyncClient()))
    return asyncio.run(
        client.generate_structured(
            schema=Mood,
            system="Label the mood.",
            user="I feel low",
            model=CHEAP_MODEL,
            prompt_id="mood",
            prompt_version="1",
            timeout_s=timeout_s,
        )
    )


def test_valid_json_is_parsed_with_usage_and_cost(api):
    route = _route(api).mock(return_value=_response('{"label": "low"}'))

    result = _ask()

    assert result.parsed == Mood(label="low")
    assert (result.stats.tokens_in, result.stats.tokens_out) == (100, 25)
    assert result.stats.cost_usd == cost_usd(CHEAP_MODEL, 100, 25, datetime.now(UTC).date())
    sent = route.calls.last.request.content.decode()
    assert "application/json" in sent
    assert "responseSchema" in sent


@pytest.mark.parametrize("text", ["not json", '{"mood": "low"}', ""])
def test_output_that_breaks_the_schema_is_invalid_but_still_costed(api, text):
    _route(api).mock(return_value=_response(text))

    with pytest.raises(LLMOutputInvalid) as error:
        _ask()

    assert error.value.stats.tokens_in == 100


def test_slow_call_raises_llm_timeout(api):
    async def hang(request):
        await asyncio.sleep(1)
        return _response('{"label": "low"}')

    _route(api).mock(side_effect=hang)

    with pytest.raises(LLMTimeout):
        _ask(timeout_s=0.01)


@pytest.mark.parametrize("code", [429, 503])
def test_busy_provider_is_tried_once_more(api, code):
    busy = httpx.Response(code, json={"error": {"code": code}})
    route = _route(api).mock(side_effect=[busy, _response('{"label": "low"}')])

    result = _ask()

    assert (result.parsed.label, result.stats.retries, route.call_count) == ("low", 1, 2)


def test_second_failure_is_given_up(api):
    route = _route(api).mock(return_value=httpx.Response(503, json={"error": {"code": 503}}))

    with pytest.raises(LLMError) as error:
        _ask()

    assert (error.value.stats.retries, route.call_count) == (1, 2)


def test_rejected_request_is_not_retried(api):
    route = _route(api).mock(return_value=httpx.Response(400, json={"error": {"code": 400}}))

    with pytest.raises(LLMError):
        _ask()

    assert route.call_count == 1
