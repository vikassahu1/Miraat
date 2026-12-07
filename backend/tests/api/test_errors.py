import json

import pytest
from fastapi.testclient import TestClient
from structlog.testing import capture_logs

EXCEPTION_TEXT = "internal detail that must stay private"


class BrokenConversationService:
    def generate_probing_question(self, text):
        raise RuntimeError(EXCEPTION_TEXT)


@pytest.fixture
def client(backend_main):
    from app.api.v1 import ui

    app = backend_main.app
    original_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[ui.get_convo_service] = BrokenConversationService
    yield TestClient(app)
    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def assert_generic_error(response, logs):
    assert response.status_code == 200
    assert "Something went wrong" in response.text
    assert EXCEPTION_TEXT not in response.text
    error_id = next(entry["error_id"] for entry in logs if "error_id" in entry)
    assert error_id in response.text


def test_conversation_error_is_generic(client):
    with capture_logs() as logs:
        response = client.post("/ui/conversation_turn", data={"user_input": "I feel tired."})

    assert_generic_error(response, logs)


def test_submit_error_is_generic(client):
    with capture_logs() as logs:
        response = client.post(
            "/ui/submit_assessment",
            data={"session_data_json": json.dumps({"bad": EXCEPTION_TEXT}), "username": "someone"},
        )

    assert_generic_error(response, logs)


def test_high_risk_message_is_still_shown(client):
    response = client.post("/ui/conversation_turn", data={"user_input": "I want to end my life"})

    assert "Please seek immediate help." in response.text
