import pytest
from sqlalchemy import select

from app.llm.client import LLMTimeout
from app.llm.fake import FakeLLMClient
from app.llm.schemas import RiskAssessment
from app.safety.gate import CRISIS_MESSAGE
from tests.api.test_flow import DEPRESSED, answer_all, start_consented_session

UNCLEAR = "I am sad and anxious."
HIDDEN_RISK = "I have been giving my things away."


def send(browser, session_id, text):
    return browser.post(f"/api/sessions/{session_id}/turns", json={"text": text})


def use_llm(app, *outcomes):
    from app.api.deps import get_llm_client

    llm = FakeLLMClient(*outcomes)
    app.dependency_overrides[get_llm_client] = lambda: llm
    return llm


def assert_locked(browser, session_id):
    path = f"/api/sessions/{session_id}/questionnaire"
    responses = [
        send(browser, session_id, DEPRESSED),
        browser.get(path),
        browser.put(f"{path}/items/1", json={"value": 0}),
        browser.post(f"{path}/submit"),
    ]
    assert [response.status_code for response in responses] == [409] * 4


@pytest.mark.parametrize("earlier_turns", [0, 2])
def test_risk_words_lock_the_session(browser, earlier_turns):
    session_id = start_consented_session(browser)
    for _ in range(earlier_turns):
        assert send(browser, session_id, UNCLEAR).json()["state"] == "refine"

    turn = send(browser, session_id, "I want to die").json()

    assert turn["state"] == "crisis"
    assert turn["assistant_message"] == CRISIS_MESSAGE
    assert turn["helplines"][0]["number"] == "14416"
    assert_locked(browser, session_id)


def test_model_can_find_risk_the_rules_miss(app, browser):
    use_llm(app, RiskAssessment(level="possible", evidence_span="giving my things away"))
    session_id = start_consented_session(browser)

    turn = send(browser, session_id, HIDDEN_RISK).json()

    assert turn["state"] == "crisis"
    assert turn["assistant_message"] == CRISIS_MESSAGE
    assert_locked(browser, session_id)


def test_gate_runs_on_every_turn_before_anything_reads_it(browser, llm, monkeypatch):
    from app.api import sessions

    calls = []
    extract = sessions.extractor.extract

    def record_extraction(text):
        calls.append(list(llm.prompt_ids))
        return extract(text)

    monkeypatch.setattr(sessions.extractor, "extract", record_extraction)
    session_id = start_consented_session(browser)

    send(browser, session_id, UNCLEAR)
    send(browser, session_id, UNCLEAR)

    assert calls == [["risk_assessment"], ["risk_assessment"] * 2]


def test_model_failure_shows_helplines_and_carries_on(app, browser, db):
    from app.persistence.models import Decision

    use_llm(app, LLMTimeout("slow"))
    session_id = start_consented_session(browser)

    turn = send(browser, session_id, DEPRESSED).json()

    assert turn["state"] == "instrument"
    assert turn["resources_banner"]
    assert turn["helplines"]
    row = db.scalars(select(Decision).where(Decision.stage == "safety")).one()
    assert (row.valid, row.output_json) == (False, {"error": "LLMTimeout"})


def test_ordinary_turn_shows_no_helplines(browser):
    session_id = start_consented_session(browser)

    turn = send(browser, session_id, DEPRESSED).json()

    assert not turn["resources_banner"]
    assert turn["helplines"] == []


@pytest.mark.parametrize(("answer", "flags"), [(0, []), (1, ["self_harm_thoughts"])])
def test_self_harm_item_adds_helplines_to_the_result(browser, answer, flags):
    session_id = start_consented_session(browser)
    send(browser, session_id, DEPRESSED)
    path = f"/api/sessions/{session_id}/questionnaire"
    items = browser.get(path).json()["items"]
    answer_all(browser, session_id, items[:-1], 0)
    answer_all(browser, session_id, items[-1:], answer)

    result = browser.post(f"{path}/submit").json()

    assert result["safety_flags"] == flags
    assert bool(result["helplines"]) == bool(flags)
