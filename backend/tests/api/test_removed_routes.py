import pytest
from fastapi.testclient import TestClient

REMOVED_ROUTES = [
    ("GET", "/"),
    ("GET", "/about"),
    ("GET", "/helplines"),
    ("GET", "/static/css/style.css"),
    ("GET", "/assessment"),
    ("GET", "/chatbot"),
    ("GET", "/test-history"),
    ("GET", "/login"),
    ("GET", "/history"),
    ("POST", "/register"),
    ("POST", "/token"),
    ("GET", "/api/v1/history/user-history"),
    ("POST", "/assess_text/"),
    ("POST", "/chatbot_response"),
    ("POST", "/get_inference_from_test/"),
    ("POST", "/get_solution_text/"),
    ("POST", "/get_test_questions/"),
    ("POST", "/start_chatbot_session"),
    ("GET", "/ui/"),
    ("GET", "/ui/initial_chat_view"),
    ("POST", "/ui/conversation_turn"),
    ("POST", "/ui/submit_assessment"),
]


@pytest.mark.parametrize(("method", "path"), REMOVED_ROUTES)
def test_removed_route_is_not_found(backend_main, method, path):
    response = TestClient(backend_main.app).request(method, path)

    assert response.status_code == 404
