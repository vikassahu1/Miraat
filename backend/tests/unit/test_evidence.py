import asyncio

import pytest
from pydantic import ValidationError

from app.domain.evidence import extract
from app.llm.client import CallStats, LLMOutputInvalid, LLMTimeout
from app.llm.fake import FakeLLMClient
from app.llm.schemas import TurnEvidence

TEXT = "I keep having nightmares about the crash."


def _answer(*quotes):
    return TurnEvidence.model_validate(
        {
            "evidence": [{"category": "trauma", "support": 0.8, "quote": q} for q in quotes],
            "off_topic": False,
            "ambiguous": False,
        }
    )


def _invalid():
    return LLMOutputInvalid("support is out of range", CallStats(latency_ms=1))


def _extract(*outcomes):
    llm = FakeLLMClient(*outcomes)
    return asyncio.run(extract(TEXT, llm)), llm


def test_quoted_evidence_is_kept():
    result, _ = _extract(_answer("nightmares"))

    assert [item.quote for item in result.evidence.evidence] == ["nightmares"]
    assert not result.fallback_used


def test_evidence_without_a_real_quote_is_dropped():
    result, _ = _extract(_answer("flashbacks", None, "", "the crash"))

    assert [item.quote for item in result.evidence.evidence] == ["the crash"]


def test_invalid_output_is_asked_again_once():
    result, llm = _extract(_invalid(), _answer("nightmares"))

    assert llm.prompt_ids == ["extract_evidence"] * 2
    assert len(result.calls) == 2
    assert result.calls[0].input_hash != result.calls[1].input_hash
    assert result.evidence.evidence
    assert not result.fallback_used


def test_two_invalid_answers_fall_back_to_no_evidence():
    result, llm = _extract(_invalid(), _invalid(), _answer("nightmares"))

    assert len(llm.prompt_ids) == 2
    assert result.evidence.evidence == []
    assert result.fallback_used


def test_unreachable_model_is_not_asked_again():
    result, llm = _extract(LLMTimeout("slow"))

    assert len(llm.prompt_ids) == 1
    assert result.fallback_used


def test_unknown_category_is_rejected():
    with pytest.raises(ValidationError):
        TurnEvidence.model_validate(
            {
                "evidence": [{"category": "stress", "support": 1, "quote": "x"}],
                "off_topic": False,
                "ambiguous": False,
            }
        )
