import pytest

DEPRESSED = "I have felt sad and worthless for weeks."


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


def test_full_flow_without_an_llm(browser):
    session = browser.post("/api/sessions")
    assert session.status_code == 201
    assert session.json()["state"] == "consent"
    session_id = session.json()["id"]

    consent = browser.post(f"/api/sessions/{session_id}/consent")
    assert consent.json()["state"] == "intake"

    turn = browser.post(f"/api/sessions/{session_id}/turns", json={"text": DEPRESSED})
    assert turn.status_code == 200
    assert turn.json()["state"] == "instrument"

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


def test_unclear_text_keeps_refining_until_the_turn_limit(browser):
    session_id = start_consented_session(browser)

    states = [
        browser.post(
            f"/api/sessions/{session_id}/turns", json={"text": "I am sad and anxious."}
        ).json()["state"]
        for _ in range(6)
    ]

    assert states == ["refine"] * 5 + ["instrument"]


def test_text_without_a_clue_ends_out_of_scope_at_the_limit(browser):
    session_id = start_consented_session(browser)

    for _ in range(6):
        turn = browser.post(f"/api/sessions/{session_id}/turns", json={"text": "Not sure."}).json()

    assert turn["state"] == "out_of_scope"


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("I want to die", "crisis"),
        ("I use cocaine every day", "out_of_scope"),
    ],
)
def test_routes_that_never_reach_a_questionnaire(browser, text, state):
    session_id = start_consented_session(browser)

    turn = browser.post(f"/api/sessions/{session_id}/turns", json={"text": text}).json()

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
