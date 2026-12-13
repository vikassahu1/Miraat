import asyncio

import pytest
from pydantic import BaseModel

from app.llm.fake import FakeLLMClient
from app.llm.replay import ReplayLLMClient, ReplayMiss, ReplayMode


class Mood(BaseModel):
    label: str


def _ask(client, user="I feel low"):
    return asyncio.run(
        client.generate_structured(
            schema=Mood,
            system="Label the mood.",
            user=user,
            model="model",
            prompt_id="mood",
            prompt_version="1",
            timeout_s=1,
        )
    )


def test_replay_returns_the_recorded_answer_without_calling_the_model(tmp_path):
    recording = ReplayLLMClient(FakeLLMClient(Mood(label="low")), tmp_path, ReplayMode.RECORD)
    recorded = _ask(recording)
    offline = FakeLLMClient()

    replayed = _ask(ReplayLLMClient(offline, tmp_path, ReplayMode.REPLAY))

    assert replayed == recorded
    assert offline.prompt_ids == []


def test_unrecorded_input_is_a_miss(tmp_path):
    _ask(ReplayLLMClient(FakeLLMClient(Mood(label="low")), tmp_path, ReplayMode.RECORD))

    with pytest.raises(ReplayMiss):
        _ask(ReplayLLMClient(FakeLLMClient(), tmp_path, ReplayMode.REPLAY), user="I feel fine")


def test_off_mode_writes_nothing(tmp_path):
    _ask(ReplayLLMClient(FakeLLMClient(Mood(label="low")), tmp_path, ReplayMode.OFF))

    assert list(tmp_path.iterdir()) == []
