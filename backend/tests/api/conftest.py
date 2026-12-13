import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session as DbSession

from app.llm.fake import FakeEvidenceExtractor, FakeLLMClient
from app.llm.schemas import (
    CategoryEvidence,
    QuestionDraft,
    Reflection,
    RiskAssessment,
    TurnEvidence,
)

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
WRITTEN_QUESTION = "What has this been like for you?"
WRITTEN_REFLECTION = "You described how things have felt lately."


class Browser(TestClient):
    """Keeps cookies and sends the CSRF and idempotency headers, as the real frontend will."""

    def request(self, method, url, **kwargs):
        if str(url).endswith("/turns"):
            kwargs["headers"] = {"Idempotency-Key": str(uuid4()), **(kwargs.get("headers") or {})}
        token = self.cookies.get("miraat_csrf")
        if token and method.upper() in UNSAFE_METHODS:
            kwargs["headers"] = {"X-CSRF-Token": token, **(kwargs.get("headers") or {})}
        return super().request(method, url, **kwargs)


class KeywordLLM:
    """Finds no risk, and supports each category whose keywords appear in the message."""

    def __init__(self):
        self.prompt_ids = []

    async def generate_structured(self, *, schema, user, prompt_id, **request):
        self.prompt_ids.append(prompt_id)
        if schema is RiskAssessment:
            answer = RiskAssessment(level="none", evidence_span=None)
        elif schema is Reflection:
            messages = json.loads(user)["messages"]
            answer = Reflection(text=WRITTEN_REFLECTION, quotes=messages[:1])
        elif schema is QuestionDraft:
            dimension = json.loads(user)["probe_dimension"]
            answer = QuestionDraft(question=WRITTEN_QUESTION, probe_dimension=dimension)
        else:
            answer = TurnEvidence(
                evidence=[
                    CategoryEvidence(category=category, support=1.0, quote=user)
                    for category in FakeEvidenceExtractor().extract(user)
                ],
                off_topic=False,
                ambiguous=False,
            )
        return await FakeLLMClient(answer).generate_structured(
            schema=schema, user=user, prompt_id=prompt_id, **request
        )


@pytest.fixture
def llm():
    return KeywordLLM()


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
