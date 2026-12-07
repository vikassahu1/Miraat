import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

FAKE_OPENING = "Fake opening summary."


class FakeReportService:
    def generate_final_report(self, session_data):
        from app.services.schemas import FinalReport

        return FinalReport(
            opening_summary=FAKE_OPENING,
            assessment_findings="Fake findings.",
            recommended_steps="Fake steps.",
        )


@pytest.fixture
def db_session(backend_main):
    from app.persistence.db import Base

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def client(backend_main, db_session):
    from app.api.v1 import ui
    from app.persistence.db import get_db

    app = backend_main.app
    original_overrides = dict(app.dependency_overrides)
    app.dependency_overrides.update(
        {
            get_db: lambda: db_session,
            ui.get_report_service: FakeReportService,
        }
    )
    yield TestClient(app)
    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)
