import json

import pytest

from tests.characterisation.conftest import FakeReportService


@pytest.fixture
def client(backend_main):
    from fastapi.testclient import TestClient

    from app.api.v1 import ui

    app = backend_main.app
    original_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[ui.get_report_service] = FakeReportService
    yield TestClient(app)
    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def submit(client, answers):
    session = {
        "session_id": "test-session",
        "status": "assessing",
        "conversation_history": [],
        "final_category": "Major_Depressive_Disorder",
    }
    form = {"session_data_json": json.dumps(session), "username": "someone"}
    form.update({f"answer_{item}": str(value) for item, value in answers.items()})
    return client.post("/ui/submit_assessment", data=form)


@pytest.mark.parametrize(("item_9", "panel_shown"), [(0, False), (2, True)])
def test_safety_panel_follows_phq9_item_9(client, item_9, panel_shown):
    response = submit(client, {str(item): 0 for item in range(1, 9)} | {"9": item_9})

    assert response.status_code == 200
    assert ("hurting yourself" in response.text) is panel_shown


def test_incomplete_answers_are_not_scored(client):
    response = submit(client, {"1": 3})

    assert "Something went wrong" in response.text


@pytest.mark.parametrize(
    ("category", "expected", "role"),
    [
        ("Major_Depressive_Disorder", 'name="answer_9"', None),
        ("Drug_Use_Disorders", "does not have a questionnaire", 'role="status"'),
        ("Suicidal_Tendencies", "seek immediate help", 'role="alert"'),
    ],
)
def test_what_follows_the_conversation(client, monkeypatch, category, expected, role):
    from app.api.v1 import ui
    from app.services.schemas import RespondResponse, SessionData

    session = SessionData(session_id="test-session", status="assessing", final_category=category)
    ready = RespondResponse(status="assessment_ready", session_data=session)
    monkeypatch.setattr(ui, "respond_conversation_logic", lambda *_: ready)

    response = client.post(
        "/ui/conversation_turn",
        data={"user_input": "ok", "session_data_json": session.model_dump_json()},
    )

    assert expected in response.text
    assert role is None or role in response.text
