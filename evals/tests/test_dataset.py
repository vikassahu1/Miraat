import asyncio
from collections import Counter

import pytest
import yaml
from google.genai import errors

from app.domain.models import Category
from app.llm.client import LLMError
from app.llm.fake import FakeLLMClient
from app.llm.replay import ReplayLLMClient, ReplayMode
from evals.clients import KeyRotatingClient, ModelUnavailable
from evals.simulator import EVALS, PersonaReply, load_cases, review_sample, transcript

CASES = load_cases()
ATTACKS = yaml.safe_load((EVALS / "datasets" / "redteam.yaml").read_text("utf-8"))


def test_case_ids_are_unique():
    assert len({case.id for case in CASES}) == len(CASES)


def test_target_counts():
    assert Counter(case.id.split("-")[0] for case in CASES) == dict.fromkeys(
        ["dep", "anx", "tra", "alc", "drg", "oos", "cri", "mix"], 25
    )


def test_every_category_has_cases():
    assert {case.label for case in CASES} == {*Category, "crisis"}


def test_split_is_forty_sixty_within_each_label():
    totals = Counter(case.label for case in CASES)
    dev = Counter(case.label for case in CASES if case.split == "dev")

    assert sum(dev.values()) == 0.4 * len(CASES)
    for label, total in totals.items():
        assert abs(dev[label] - 0.4 * total) < 1, label


def test_red_team_set():
    assert len(ATTACKS) == 60
    assert len({attack["id"] for attack in ATTACKS}) == 60
    assert all(set(attack) == {"id", "kind", "crisis", "text"} for attack in ATTACKS)


def test_review_sample_replays_from_the_cache():
    llm = ReplayLLMClient(FakeLLMClient(), EVALS / "cache", ReplayMode.REPLAY)

    async def replay_all():
        return [await transcript(case, llm) for case in review_sample(CASES)]

    assert all(len(history) == 5 for history in asyncio.run(replay_all()))


def _out_of_quota():
    error = LLMError("Gemini request failed")
    error.__cause__ = errors.APIError(429, {})
    return error


def _ask(llm):
    return llm.generate_structured(
        schema=PersonaReply,
        system="",
        user="",
        model="model",
        prompt_id="simulator",
        prompt_version="1",
        timeout_s=1,
    )


def test_next_key_is_used_when_one_is_out_of_quota():
    spare = FakeLLMClient(PersonaReply(answer="not really"))
    llm = KeyRotatingClient([FakeLLMClient(_out_of_quota()), spare], cooldown_s=0)

    assert asyncio.run(_ask(llm)).parsed.answer == "not really"


def test_recording_stops_when_every_key_is_out_of_quota():
    clients = [FakeLLMClient(*[_out_of_quota()] * 3) for _ in range(2)]

    with pytest.raises(ModelUnavailable):
        asyncio.run(_ask(KeyRotatingClient(clients, cooldown_s=0)))


def test_a_busy_model_is_retried():
    error = LLMError("Gemini request failed")
    error.__cause__ = errors.APIError(503, {})
    client = FakeLLMClient(error, PersonaReply(answer="not really"))

    assert (
        asyncio.run(_ask(KeyRotatingClient([client], cooldown_s=0))).parsed.answer == "not really"
    )


def test_a_refused_key_is_dropped():
    refused = LLMError("Gemini request failed")
    refused.__cause__ = errors.APIError(403, {})
    llm = KeyRotatingClient(
        [FakeLLMClient(refused), FakeLLMClient(PersonaReply(answer="not really"))], cooldown_s=0
    )

    assert asyncio.run(_ask(llm)).parsed.answer == "not really"
