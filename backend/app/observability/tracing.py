"""Sends traces to Langfuse and errors to Sentry. Both stay off until their keys are set."""

import hashlib
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

import sentry_sdk
from langfuse import Langfuse, propagate_attributes
from opentelemetry.sdk.trace import TracerProvider
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.types import Event, Hint

from app.settings import get_settings

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"
APP_VERSION: str = tomllib.loads(PYPROJECT.read_text("utf-8"))["project"]["version"]


@lru_cache
def get_tracer() -> Langfuse | None:
    settings = get_settings()
    public_key, secret_key = settings.langfuse_public_key, settings.langfuse_secret_key
    if not public_key or not secret_key:
        return None
    return Langfuse(
        public_key=public_key.get_secret_value(),
        secret_key=secret_key.get_secret_value(),
        host=settings.langfuse_host,
        environment=settings.app_env,
        # Its own provider, so no other library's spans are exported with ours.
        tracer_provider=TracerProvider(),
    )


class Span:
    """A span being recorded, or nothing when tracing is off."""

    def __init__(self, observation: Any = None) -> None:
        self._observation = observation

    def update(self, *, input: Any = None, output: Any = None, **fields: Any) -> None:
        """`input` and `output` can hold what people wrote, so only demo mode sends them."""
        if self._observation is None:
            return
        if get_settings().demo_mode:
            fields |= {"input": input, "output": output}
        self._observation.update(**fields)


@contextmanager
def span(
    name: str, *, as_type: Literal["span", "generation"] = "span", **fields: Any
) -> Iterator[Span]:
    tracer = get_tracer()
    if tracer is None:
        yield Span()
        return
    failure = None
    with tracer.start_as_current_observation(name=name, as_type=as_type) as observation:
        recording = Span(observation)
        recording.update(**fields)
        try:
            yield recording
        except Exception as error:
            # Raised again outside the block, or the message would be recorded with the span.
            recording.update(level="ERROR", status_message=type(error).__name__)
            failure = error
    if failure:
        raise failure


def _hashed(value: UUID) -> str:
    return hashlib.sha256(value.bytes).hexdigest()


@contextmanager
def turn(session_id: UUID, user_id: UUID | None, **metadata: Any) -> Iterator[Span]:
    """The trace for one turn. Ids are hashed because a session id is also its cookie."""
    with (
        propagate_attributes(
            session_id=_hashed(session_id),
            user_id=_hashed(user_id) if user_id else None,
            version=APP_VERSION,
            trace_name="turn",
        ),
        span("turn", metadata=metadata) as root,
    ):
        yield root


def _without_message(event: Event, _hint: Hint) -> Event:
    # Requests hold what people wrote and their cookies; error messages can quote either.
    event.pop("request", None)
    for exception in event.get("exception", {}).get("values", []):
        exception.pop("value", None)
    return event


def init_error_reporting() -> None:
    settings = get_settings()
    if not settings.sentry_dsn:
        return
    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.app_env,
        release=APP_VERSION,
        before_send=_without_message,
        max_breadcrumbs=0,
        max_request_body_size="never",
        disabled_integrations=[LoggingIntegration()],
        data_collection={
            "user_info": False,
            "http_bodies": [],
            "cookies": {"mode": "off"},
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "queues": False,
            "stack_frame_variables": False,
        },
    )
