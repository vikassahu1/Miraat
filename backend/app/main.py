from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api import auth, events, helplines, me, questionnaire, results, sessions
from app.api.errors import hide_errors
from app.api.limiter import limiter
from app.api.v1 import pages
from app.observability.logging import configure_logging
from app.observability.tracing import init_error_reporting
from app.settings import get_settings


def create_app() -> FastAPI:
    configure_logging(get_settings().log_level)
    init_error_reporting()
    app = FastAPI(title="Miraat")
    app.middleware("http")(hide_errors)
    app.state.limiter = limiter
    app.add_exception_handler(
        RateLimitExceeded,
        _rate_limit_exceeded_handler,  # type: ignore[arg-type]
    )
    app.mount("/static", StaticFiles(directory="static"), name="static")
    app.include_router(pages.router)
    for router in (
        auth.router,
        me.router,
        sessions.router,
        events.router,
        questionnaire.router,
        results.router,
        helplines.router,
    ):
        app.include_router(router)
    return app
