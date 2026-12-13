import pytest

from tests.api.test_flow import DEPRESSED, describe, start_consented_session


@pytest.fixture
def at_instrument(browser):
    session_id = start_consented_session(browser)
    describe(browser, session_id, DEPRESSED)
    return session_id


def test_turn_before_consent_is_refused(browser):
    session_id = browser.post("/api/sessions").json()["id"]

    response = browser.post(f"/api/sessions/{session_id}/turns", json={"text": DEPRESSED})

    assert response.status_code == 409


def test_turn_after_the_questionnaire_started_is_refused(browser, at_instrument):
    response = browser.post(f"/api/sessions/{at_instrument}/turns", json={"text": DEPRESSED})

    assert response.status_code == 409


def test_consent_cannot_be_recorded_twice(browser):
    session_id = start_consented_session(browser)

    assert browser.post(f"/api/sessions/{session_id}/consent").status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {"text": "x" * 2001},
        {"text": "   "},
        {},
        {"text": DEPRESSED, "state": "report"},
        {"text": DEPRESSED, "choice": "anxiety"},
    ],
)
def test_bad_turn_is_not_accepted(browser, body):
    session_id = start_consented_session(browser)

    response = browser.post(f"/api/sessions/{session_id}/turns", json=body)

    assert response.status_code == 422


def test_longest_allowed_turn_is_accepted(browser):
    session_id = start_consented_session(browser)

    response = browser.post(f"/api/sessions/{session_id}/turns", json={"text": "a" * 2000})

    assert response.status_code == 200


def test_submit_with_missing_items_is_refused(browser, at_instrument):
    browser.put(f"/api/sessions/{at_instrument}/questionnaire/items/1", json={"value": 1})

    response = browser.post(f"/api/sessions/{at_instrument}/questionnaire/submit")

    assert response.status_code == 422
    assert browser.get("/api/sessions/current").json()["state"] == "instrument"


@pytest.mark.parametrize(("item", "value", "status"), [("1", 9, 422), ("99", 1, 404)])
def test_bad_answer_is_refused(browser, at_instrument, item, value, status):
    response = browser.put(
        f"/api/sessions/{at_instrument}/questionnaire/items/{item}", json={"value": value}
    )

    assert response.status_code == status


def test_answer_can_be_changed_before_submitting(browser, at_instrument):
    path = f"/api/sessions/{at_instrument}/questionnaire"
    browser.put(f"{path}/items/1", json={"value": 3})
    browser.put(f"{path}/items/1", json={"value": 0})

    first = browser.get(path).json()["items"][0]

    assert first["answer"] == 0


def test_questionnaire_is_closed_before_the_instrument_state(browser):
    session_id = start_consented_session(browser)

    assert browser.get(f"/api/sessions/{session_id}/questionnaire").status_code == 409


def test_submitted_session_cannot_be_submitted_again(browser, at_instrument):
    items = browser.get(f"/api/sessions/{at_instrument}/questionnaire").json()["items"]
    for item in items:
        browser.put(
            f"/api/sessions/{at_instrument}/questionnaire/items/{item['id']}", json={"value": 0}
        )
    browser.post(f"/api/sessions/{at_instrument}/questionnaire/submit")

    response = browser.post(f"/api/sessions/{at_instrument}/questionnaire/submit")

    assert response.status_code == 409


def finished_result_id(browser, session_id):
    items = browser.get(f"/api/sessions/{session_id}/questionnaire").json()["items"]
    for item in items:
        browser.put(
            f"/api/sessions/{session_id}/questionnaire/items/{item['id']}", json={"value": 0}
        )
    return browser.post(f"/api/sessions/{session_id}/questionnaire/submit").json()["id"]


def test_another_browser_cannot_use_the_session(new_browser, browser, at_instrument):
    other = new_browser()
    item_path = f"/api/sessions/{at_instrument}/questionnaire/items/1"

    responses = [
        other.post(f"/api/sessions/{at_instrument}/consent"),
        other.post(f"/api/sessions/{at_instrument}/turns", json={"text": DEPRESSED}),
        other.get(f"/api/sessions/{at_instrument}/questionnaire"),
        other.put(item_path, json={"value": 1}),
        other.post(f"/api/sessions/{at_instrument}/questionnaire/submit"),
    ]

    assert [response.status_code for response in responses] == [404] * 5


def test_another_browser_cannot_read_the_result(new_browser, browser, at_instrument):
    result_id = finished_result_id(browser, at_instrument)
    other = new_browser()

    assert other.get(f"/api/results/{result_id}").status_code == 404
    assert other.get(f"/api/results/{result_id}/pdf").status_code == 404


def test_caller_without_a_session_gets_nothing(client, at_instrument):
    assert client.get(f"/api/sessions/{at_instrument}/questionnaire").status_code == 404
    assert client.get("/api/results/00000000-0000-0000-0000-000000000000").status_code == 404


def test_unsafe_requests_need_the_csrf_header(client, browser):
    client.cookies.update(browser.cookies)

    assert client.post("/api/sessions").status_code == 403
