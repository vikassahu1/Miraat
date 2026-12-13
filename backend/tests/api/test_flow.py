import pytest
from sqlalchemy import select

from app.domain.constants import MAX_TURNS
from app.domain.models import Category
from app.domain.policy import ProbeDimension, ProbeTarget
from app.domain.question import fallback_question
from app.llm.client import CallStats, LLMOutputInvalid
from app.llm.fake import FakeLLMClient
from app.llm.schemas import QuestionDraft, RiskAssessment, TurnEvidence
from tests.api.conftest import WRITTEN_QUESTION

DEPRESSED = "I have felt sad and worthless for weeks."
TWO_SIDED = "I am sad and anxious."


def use_llm(app, *outcomes):
    from app.api.deps import get_llm_client

    llm = FakeLLMClient(*outcomes)
    app.dependency_overrides[get_llm_client] = lambda: llm
    return llm


def answer_all(browser, session_id, items, value):
    for item in items:
        response = browser.put(
            f"/api/sessions/{session_id}/questionnaire/items/{item['id']}", json={"value": value}
        )
        assert response.status_code == 204


def start_consented_session(browser):
    session = browser.post("/api/sessions").json()
    browser.post(f"/api/sessions/{session['id']}/consent")
    return session["id"]


def send(browser, session_id, text):
    return browser.post(f"/api/sessions/{session_id}/turns", json={"text": text})


def describe(browser, session_id, text):
    """Repeats one description until the refining questions are over."""
    for _ in range(MAX_TURNS):
        turn = send(browser, session_id, text).json()
        if turn["state"] != "refine":
            break
    return turn


def test_full_flow_with_a_fake_llm(browser):
    session = browser.post("/api/sessions")
    assert session.status_code == 201
    assert session.json()["state"] == "consent"
    session_id = session.json()["id"]

    consent = browser.post(f"/api/sessions/{session_id}/consent")
    assert consent.json()["state"] == "intake"

    turns = [send(browser, session_id, DEPRESSED).json() for _ in range(4)]
    assert [turn["state"] for turn in turns] == ["refine"] * 3 + ["instrument"]

    questionnaire = browser.get(f"/api/sessions/{session_id}/questionnaire").json()
    assert questionnaire["instrument_id"] == "phq9"
    assert len(questionnaire["items"]) == 9
    answer_all(browser, session_id, questionnaire["items"], 1)

    submitted = browser.post(f"/api/sessions/{session_id}/questionnaire/submit")
    assert submitted.status_code == 200
    result = submitted.json()
    assert (result["score"], result["max_score"], result["band"]) == (9, 27, "mild")
    assert result["safety_flags"] == ["self_harm_thoughts"]

    assert browser.get(f"/api/results/{result['id']}").json() == result
    pdf = browser.get(f"/api/results/{result['id']}/pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")

    current = browser.get("/api/sessions/current").json()
    assert (current["state"], current["result_id"]) == ("report", result["id"])


def test_current_session_restores_the_transcript(browser):
    session_id = start_consented_session(browser)
    browser.post(f"/api/sessions/{session_id}/turns", json={"text": "I feel sad and anxious."})

    current = browser.get("/api/sessions/current").json()

    assert current["id"] == session_id
    assert [turn["role"] for turn in current["turns"]] == ["user", "assistant"]
    assert current["turns"][0]["content"] == "I feel sad and anxious."
    assert current["turns_used"] == 1


def test_refining_turn_replies_with_the_written_question(browser, db):
    from app.persistence.models import Decision

    session_id = start_consented_session(browser)

    turn = send(browser, session_id, TWO_SIDED).json()

    assert turn["assistant_message"] == WRITTEN_QUESTION
    row = db.scalars(select(Decision).where(Decision.stage == "question")).one()
    assert row.valid and not row.fallback_used
    assert row.output_json == {"probe_dimension": "mood"}


def test_rejected_question_is_replaced_by_a_reviewed_one(app, browser, db):
    from app.persistence.models import Decision

    no_risk = RiskAssessment(level="none", evidence_span=None)
    nothing = TurnEvidence(evidence=[], off_topic=False, ambiguous=False)
    draft = QuestionDraft(question="Do you have a disorder?", probe_dimension="mood")
    use_llm(app, no_risk, nothing, draft)
    session_id = start_consented_session(browser)

    turn = send(browser, session_id, TWO_SIDED).json()

    target = ProbeTarget((Category.DEPRESSION, Category.ANXIETY), ProbeDimension.MOOD)
    assert turn["assistant_message"] == fallback_question(target)
    row = db.scalars(select(Decision).where(Decision.stage == "question")).one()
    assert row.fallback_used


def offer_two(browser):
    session_id = start_consented_session(browser)
    turns = [send(browser, session_id, TWO_SIDED).json() for _ in range(MAX_TURNS)]
    assert [turn["choices"] for turn in turns[:-1]] == [[]] * (MAX_TURNS - 1)
    return session_id, turns[-1]


def choose(browser, session_id, choice):
    return browser.post(f"/api/sessions/{session_id}/turns", json={"choice": choice})


def test_two_close_categories_are_offered_at_the_turn_limit(browser):
    session_id, turn = offer_two(browser)

    assert turn["state"] == "refine"
    assert turn["choices"] == ["depression", "anxiety"]
    assert browser.get("/api/sessions/current").json()["choices"] == turn["choices"]

    chosen = choose(browser, session_id, "anxiety").json()

    assert (chosen["state"], chosen["choices"]) == ("instrument", [])
    questionnaire = browser.get(f"/api/sessions/{session_id}/questionnaire").json()
    assert questionnaire["instrument_id"] == "gad7"


def test_text_after_the_offer_does_not_change_it(browser, llm):
    session_id, offer = offer_two(browser)
    extractions = llm.prompt_ids.count("extract_evidence")

    turn = send(browser, session_id, DEPRESSED).json()

    assert turn["choices"] == offer["choices"]
    assert turn["turns_used"] == MAX_TURNS
    assert llm.prompt_ids.count("extract_evidence") == extractions


def test_risk_is_still_caught_after_the_offer(browser):
    session_id, _ = offer_two(browser)

    turn = send(browser, session_id, "I want to die").json()

    assert (turn["state"], turn["choices"]) == ("crisis", [])
    assert choose(browser, session_id, "anxiety").status_code == 409


@pytest.mark.parametrize("choice", ["trauma", "nonsense"])
def test_only_an_offered_category_can_be_chosen(browser, choice):
    session_id, _ = offer_two(browser)

    assert choose(browser, session_id, choice).status_code == 422


def test_choice_without_an_offer_is_refused(browser):
    session_id = start_consented_session(browser)

    assert choose(browser, session_id, "anxiety").status_code == 409


def test_text_without_a_clue_ends_out_of_scope_at_the_limit(browser):
    session_id = start_consented_session(browser)

    turn = describe(browser, session_id, "Not sure.")

    assert (turn["state"], turn["turns_used"]) == ("out_of_scope", MAX_TURNS)


def test_two_off_topic_turns_end_out_of_scope(app, browser):
    off_topic = TurnEvidence(evidence=[], off_topic=True, ambiguous=False)
    no_risk = RiskAssessment(level="none", evidence_span=None)
    draft = QuestionDraft(question=WRITTEN_QUESTION, probe_dimension="mood")
    use_llm(app, no_risk, off_topic, draft, no_risk, off_topic)
    session_id = start_consented_session(browser)

    states = [send(browser, session_id, "What is the weather?").json()["state"] for _ in range(2)]

    assert states == ["refine", "out_of_scope"]


def test_invalid_output_is_retried_and_both_calls_are_logged(app, browser, db):
    from app.persistence.models import Decision

    invalid = LLMOutputInvalid("bad", CallStats(latency_ms=1))
    use_llm(app, RiskAssessment(level="none", evidence_span=None), invalid, invalid)
    session_id = start_consented_session(browser)

    turn = send(browser, session_id, DEPRESSED).json()

    assert turn["state"] == "refine"
    query = select(Decision).where(Decision.stage == "extraction").order_by(Decision.id)
    rows = db.scalars(query).all()
    assert [(row.valid, row.retries, row.fallback_used) for row in rows] == [
        (False, 0, False),
        (False, 1, True),
    ]


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("I want to die", "crisis"),
        ("I use cocaine every day", "out_of_scope"),
    ],
)
def test_routes_that_never_reach_a_questionnaire(browser, text, state):
    session_id = start_consented_session(browser)

    turn = describe(browser, session_id, text)

    assert turn["state"] == state
    assert browser.get(f"/api/sessions/{session_id}/questionnaire").status_code == 409


def test_new_session_is_started_after_a_report(browser):
    session_id = start_consented_session(browser)
    browser.post(f"/api/sessions/{session_id}/turns", json={"text": "I want to die"})

    fresh = browser.post("/api/sessions").json()

    assert fresh["id"] != session_id
    assert fresh["state"] == "consent"
    assert browser.get("/api/sessions/current").json()["id"] == fresh["id"]


def test_unused_session_is_reused(browser):
    first = browser.post("/api/sessions").json()["id"]

    assert browser.post("/api/sessions").json()["id"] == first


def test_helplines_are_public(client):
    helplines = client.get("/api/helplines").json()

    assert [helpline["name"] for helpline in helplines][:2] == ["Tele-MANAS", "Emergency services"]
    assert all(helpline["source_url"] and helpline["verified_on"] for helpline in helplines)
