import json
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api import auth, me
from app.api.limiter import limiter
from app.api.v1 import pages, ui
from app.instruments.registry import load_instruments
from app.observability.logging import configure_logging
from app.services.assessment_service import AssessmentService
from app.services.conversation_service import ConversationService
from app.services.report_service import FinalReportService
from app.services.triage_service import TriageService
from app.settings import get_settings

ASSESSMENT_DIR = Path(__file__).resolve().parents[1] / "core_logic" / "Assessment"


def _load_assessment_json(file_name: str) -> dict:
    return json.loads((ASSESSMENT_DIR / file_name).read_text(encoding="utf-8"))


def _wire_services(app: FastAPI) -> None:
    """Builds the shared services and plugs them into the routers' placeholder dependencies."""
    knowledge_base = _load_assessment_json("mapping.json")["Mental_Health_Tests"]
    instruments = load_instruments()

    conversation_service = ConversationService(knowledge_base=knowledge_base)
    triage_service = TriageService(categories=list(knowledge_base))
    report_service = FinalReportService()

    def get_assessment_service(
        reports: FinalReportService = Depends(ui.get_report_service),
    ) -> AssessmentService:
        return AssessmentService(instruments=instruments, report_service=reports)

    app.dependency_overrides.update(
        {
            ui.get_convo_service: lambda: conversation_service,
            ui.get_triage_service: lambda: triage_service,
            ui.get_report_service: lambda: report_service,
            ui.get_assessment_service: get_assessment_service,
        }
    )


def create_app() -> FastAPI:
    configure_logging(get_settings().log_level)
    app = FastAPI(title="Miraat")
    app.state.limiter = limiter
    app.add_exception_handler(
        RateLimitExceeded,
        _rate_limit_exceeded_handler,  # type: ignore[arg-type]
    )
    app.mount("/static", StaticFiles(directory="static"), name="static")
    _wire_services(app)
    app.include_router(pages.router)
    app.include_router(ui.router, prefix="/ui", tags=["UI - Presentation"])
    app.include_router(auth.router)
    app.include_router(me.router)
    return app
