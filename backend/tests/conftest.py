import os
import tempfile
from pathlib import Path
from unittest import mock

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
    """Imports main with no real database, keys or BART download."""
    env = {
        "DATABASE_URL": f"sqlite:///{tempfile.mkdtemp()}/test.db",
        "ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "GOOGLE_API_KEY": "unused",
    }
    with pytest.MonkeyPatch.context() as patch:
        for name, value in env.items():
            patch.setenv(name, value)
        # Templates are resolved relative to the working directory.
        patch.chdir(BACKEND_DIR)
        patch.syspath_prepend(str(BACKEND_DIR))
        with mock.patch("transformers.pipeline"):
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
