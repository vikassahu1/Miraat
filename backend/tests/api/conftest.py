import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session as DbSession

from app.llm.fake import FakeLLMClient
from app.llm.schemas import RiskAssessment

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class Browser(TestClient):
    """Keeps cookies and echoes the CSRF cookie in the header, as the real frontend will."""

    def request(self, method, url, **kwargs):
        token = self.cookies.get("miraat_csrf")
        if token and method.upper() in UNSAFE_METHODS:
            kwargs["headers"] = {"X-CSRF-Token": token, **(kwargs.get("headers") or {})}
        return super().request(method, url, **kwargs)


@pytest.fixture
def llm():
    """Finds no risk in any turn, so tests only meet the safety rules."""
    return FakeLLMClient(*[RiskAssessment(level="none", evidence_span=None)] * 20)


@pytest.fixture
def app(backend_main, sqlite_engine, llm):
    from app.api.deps import get_llm_client
    from app.api.limiter import limiter
    from app.persistence.db import get_db

    def get_test_db():
        with DbSession(sqlite_engine) as db:
            yield db

    app = backend_main.app
    original_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = get_test_db
    app.dependency_overrides[get_llm_client] = lambda: llm
    limiter.reset()
    yield app
    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


@pytest.fixture
def client(app):
    """No cookies handled for the caller, so tests can send exactly what they want."""
    return TestClient(app)


@pytest.fixture
def new_browser(app):
    """Starts a browser with a session and CSRF cookie, like a first page load."""

    def start():
        browser = Browser(app)
        assert browser.get("/api/auth/me").status_code == 200
        return browser

    return start


@pytest.fixture
def browser(new_browser):
    return new_browser()


@pytest.fixture
def db(sqlite_engine):
    with DbSession(sqlite_engine) as db:
        yield db
