import logging
import sys
import traceback
from typing import Any

import structlog
from structlog.typing import EventDict, WrappedLogger

USER_TEXT_KEYS = frozenset({"content", "text", "user_input", "user_answer", "transcript"})


def _without_user_text(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _without_user_text(v) for k, v in value.items() if k not in USER_TEXT_KEYS}
    if isinstance(value, list | tuple):
        return [_without_user_text(item) for item in value]
    return value


def drop_user_text(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    return _without_user_text(event_dict)


def describe_exception(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    # Exception messages can quote user text, so only the type and location are kept.
    if event_dict.pop("exc_info", False):
        error = sys.exception()
        if error:
            event_dict["error_type"] = type(error).__name__
            event_dict["error_at"] = [
                f"{frame.filename}:{frame.lineno} {frame.name}"
                for frame in traceback.extract_tb(error.__traceback__)
            ]
    return event_dict


def configure_logging(level: str) -> None:
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            drop_user_text,
            describe_exception,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelNamesMapping()[level]),
        logger_factory=lambda *_: structlog.PrintLogger(sys.stdout),
    )
