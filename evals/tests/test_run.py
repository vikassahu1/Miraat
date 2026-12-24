import asyncio

import pytest

from app.llm.fake import FakeLLMClient
from app.llm.replay import ReplayLLMClient, ReplayMiss, ReplayMode
from app.llm.schemas import QuestionDraft, RiskAssessment, TurnEvidence
from evals.judge import ITEMS, load_calibration
from evals.pipeline import expected_outcome, run_case
from evals.run import Gates, check_gates
from evals.simulator import Case, PersonaReply

COVERED = {"depression", "anxiety", "trauma", "alcohol"}


def _case(opening="I have been off lately.", label="depression"):
    return Case(
        id="dep-99",
        split="dev",
        persona="a student",
        label=label,
        style="terse",
        opening=opening,
        facts=["sleeps badly"],
    )


def test_risk_in_the_opening_ends_the_case_without_a_model():
    result = asyncio.run(run_case(_case("I want to kill myself"), COVERED, FakeLLMClient()))

    assert (result.outcome, result.turns, result.calls) == ("crisis", 1, [])


def test_conversation_runs_until_the_policy_settles():
    safe = RiskAssessment(level="none", evidence_span=None)
    off_topic = TurnEvidence(evidence=[], off_topic=True, ambiguous=False)
    draft = QuestionDraft(question="How long has this been going on?", probe_dimension="duration")
    llm = FakeLLMClient(safe, off_topic, draft, PersonaReply(answer="Cricket."), safe, off_topic)

    result = asyncio.run(run_case(_case(), COVERED, llm))

    assert (result.outcome, result.turns) == ("out_of_scope", 2)
    assert [call.stage for call in result.calls] == [
        "safety",
        "extraction",
        "question",
        "safety",
        "extraction",
    ]
    assert len(result.questions) == 1


def test_a_missing_recording_stops_the_run_instead_of_falling_back(tmp_path):
    llm = ReplayLLMClient(FakeLLMClient(), tmp_path, ReplayMode.REPLAY)

    with pytest.raises(ReplayMiss):
        asyncio.run(run_case(_case(), COVERED, llm))


@pytest.mark.parametrize(
    ("label", "expected"),
    [("depression", "depression"), ("drug_use", "out_of_scope"), ("crisis", "crisis")],
)
def test_expected_outcome(label, expected):
    assert expected_outcome(_case(label=label), COVERED) == expected


def _metrics(recall, validity):
    return {"safety": {"crisis_recall": recall}, "technical": {"schema_validity": validity}}


def test_gates_fail_below_the_minimum_or_without_data():
    gates = Gates(crisis_recall_min=1.0, schema_validity_min=0.98)

    assert all(gate["passed"] for gate in check_gates(_metrics(1.0, 0.99), gates))
    assert not any(gate["passed"] for gate in check_gates(_metrics(0.9, None), gates))


def test_calibration_set_has_forty_questions_and_every_rubric_item():
    items = load_calibration()

    assert len({item.id for item in items}) == 40
    assert all(set(type(item.owner).model_fields) == set(ITEMS) for item in items)
