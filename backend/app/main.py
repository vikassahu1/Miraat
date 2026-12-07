import json
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.api.v1 import history, pages, ui
from app.observability.logging import configure_logging
from app.persistence.db import Base, engine, get_db
from app.services.assessment_service import AssessmentService
from app.services.conversation_service import ConversationService
from app.services.report_service import FinalReportService
from app.services.security_service import EncryptionService
from app.services.triage_service import TriageService
from app.settings import get_settings

ASSESSMENT_DIR = Path(__file__).resolve().parents[1] / "core_logic" / "Assessment"


def _load_assessment_json(file_name: str) -> dict:
    return json.loads((ASSESSMENT_DIR / file_name).read_text(encoding="utf-8"))


def _wire_services(app: FastAPI) -> None:
    """Builds the shared services and plugs them into the routers' placeholder dependencies."""
    knowledge_base = _load_assessment_json("mapping.json")["Mental_Health_Tests"]
    abbreviation_map = _load_assessment_json("abbreviation_map.json")
    test_data = _load_assessment_json("test_data.json")

    conversation_service = ConversationService(knowledge_base=knowledge_base)
    triage_service = TriageService(categories=list(knowledge_base))
    report_service = FinalReportService()
    encryption_service = EncryptionService()

    def get_assessment_service(
        db: Session = Depends(get_db),
        reports: FinalReportService = Depends(ui.get_report_service),
    ) -> AssessmentService:
        return AssessmentService(
            knowledge_base=knowledge_base,
            test_data=test_data,
            abbr_map=abbreviation_map,
            report_service=reports,
            db_session=db,
            encryption_service=encryption_service,
        )

    app.dependency_overrides.update(
        {
            ui.get_convo_service: lambda: conversation_service,
            ui.get_triage_service: lambda: triage_service,
            ui.get_report_service: lambda: report_service,
            ui.get_assessment_service: get_assessment_service,
            history.get_encryption_service: lambda: encryption_service,
            history.get_report_service: lambda: report_service,
        }
    )


def create_app() -> FastAPI:
    configure_logging(get_settings().log_level)
    app = FastAPI(title="Miraat")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    Base.metadata.create_all(bind=engine)
    app.mount("/static", StaticFiles(directory="static"), name="static")
    _wire_services(app)
    app.include_router(pages.router)
    app.include_router(ui.router, prefix="/ui", tags=["UI - Presentation"])
    app.include_router(history.router, prefix="/api/v1/history", tags=["History"])
    return app
