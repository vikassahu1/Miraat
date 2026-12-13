"""Turns an unexpected error into a fixed message with an id that finds it in the logs."""

from collections.abc import Awaitable, Callable
from uuid import uuid4

import sentry_sdk
import structlog
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse

log = structlog.get_logger()

UNEXPECTED_ERROR = "Something went wrong on our side. Please try again."


async def hide_errors(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    try:
        return await call_next(request)
    except Exception:
        correlation_id = uuid4().hex
        # The route template, because real paths hold session ids.
        route = getattr(request.scope.get("route"), "path", None)
        log.error("request_failed", correlation_id=correlation_id, route=route, exc_info=True)
        with sentry_sdk.new_scope() as scope:
            scope.set_tag("correlation_id", correlation_id)
            sentry_sdk.capture_exception()
        return JSONResponse(
            {"detail": UNEXPECTED_ERROR, "correlation_id": correlation_id},
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
