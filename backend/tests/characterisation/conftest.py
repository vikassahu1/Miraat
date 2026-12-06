import tempfile
from pathlib import Path
from unittest import mock

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[2]
FAKE_OPENING = "Fake opening summary."


class FakeReportService:
    def generate_final_report(self, session_data):
        from app.services.schemas import FinalReport

        return FinalReport(
            opening_summary=FAKE_OPENING,
            assessment_findings="Fake findings.",
            recommended_steps="Fake steps.",
        )


@pytest.fixture(scope="session")
def backend_main():
    """Imports main with no real database, keys or BART download."""
    env = {
        "DATABASE_URL": f"sqlite:///{tempfile.mkdtemp()}/characterisation.db",
        "SECRET_KEY": "characterisation-secret",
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
def db_session(backend_main):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    backend_main.Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def client(backend_main, db_session):
    from app.api.v1 import ui
    from app.services.assessment_service import AssessmentService

    assessment_service = AssessmentService(
        knowledge_base=backend_main.KNOWLEDGE_BASE,
        test_data=backend_main.TEST_DATA,
        abbr_map=backend_main.ABBREVIATION_MAP,
        report_service=FakeReportService(),
        db_session=db_session,
        encryption_service=backend_main.encryption_service_instance,
    )
    app = backend_main.app
    original_overrides = dict(app.dependency_overrides)
    app.dependency_overrides.update(
        {
            backend_main.get_db: lambda: db_session,
            ui.get_assessment_service: lambda: assessment_service,
            ui.get_report_service: FakeReportService,
        }
    )
    yield TestClient(app)
    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)
