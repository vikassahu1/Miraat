import json
import os
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
# Read before any fixture replaces it.
SERVER_DATABASE_URL = os.environ.get("DATABASE_URL", "")


@pytest.fixture
def postgres_url():
    if not SERVER_DATABASE_URL.startswith("postgresql"):
        pytest.skip("DATABASE_URL does not point to Postgres")
    return SERVER_DATABASE_URL


@pytest.fixture(scope="session")
def backend_main():
    """Imports main with no real database or keys."""
    env = {
        "DATABASE_URL": f"sqlite:///{tempfile.mkdtemp()}/test.db",
        "ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "GEMINI_API_KEY": "unused",
        # Empty, so keys in a local .env never send test data anywhere.
        "LANGFUSE_PUBLIC_KEY": "",
        "LANGFUSE_SECRET_KEY": "",
        "SENTRY_DSN": "",
        "DEMO_MODE": "false",
    }
    with pytest.MonkeyPatch.context() as patch:
        for name, value in env.items():
            patch.setenv(name, value)
        # Templates are resolved relative to the working directory.
        patch.chdir(BACKEND_DIR)
        patch.syspath_prepend(str(BACKEND_DIR))
        import main

        yield main


@pytest.fixture
def sqlite_engine(backend_main):
    """All tables in memory, with foreign keys enforced so deletes cascade as in Postgres."""
    from app.persistence.models import Base

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def exported(backend_main, monkeypatch):
    """Traces go to memory instead of Langfuse. Returns a function that reads them."""
    from langfuse import Langfuse
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    from app.observability import tracing

    exporter = InMemorySpanExporter()
    tracer = Langfuse(
        public_key=f"pk-{uuid4().hex}",
        secret_key="sk",
        span_exporter=exporter,
        tracer_provider=TracerProvider(),
    )
    monkeypatch.setattr(tracing, "get_tracer", lambda: tracer)

    def read():
        tracer.flush()
        spans = exporter.get_finished_spans()
        everything = json.dumps(
            [[s.name, dict(s.attributes), [dict(e.attributes) for e in s.events]] for s in spans],
            default=str,
        )
        return spans, everything

    return read
