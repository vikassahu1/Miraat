"""Deletes expired data. Run with `python -m app.jobs.purge`."""

from datetime import UTC, datetime

import structlog
from sqlalchemy import and_, delete, or_
from sqlalchemy.orm import Session as DbSession

from app.observability.logging import configure_logging
from app.persistence.db import SessionLocal
from app.persistence.models import Decision, Result, Session
from app.persistence.retention import (
    ACCOUNT_RESULT_TTL,
    ANONYMOUS_RESULT_TTL,
    DECISION_LOG_TTL,
)
from app.settings import get_settings

log = structlog.get_logger()


def purge(db: DbSession, now: datetime) -> dict[str, int]:
    """Returns how many results, decision logs and sessions were deleted.

    Deleting a session also deletes its turns, answers and remaining results.
    """
    # The session is only used here to run the deletes, so its loaded rows need no syncing.
    run = db.execute
    no_sync = {"synchronize_session": False}
    results = run(
        delete(Result)
        .where(
            or_(
                and_(Result.user_id.is_(None), Result.created_at < now - ANONYMOUS_RESULT_TTL),
                Result.created_at < now - ACCOUNT_RESULT_TTL,
            )
        )
        .execution_options(**no_sync)
    )
    decisions = run(
        delete(Decision)
        .where(Decision.created_at < now - DECISION_LOG_TTL)
        .execution_options(**no_sync)
    )
    sessions = run(delete(Session).where(Session.expires_at < now).execution_options(**no_sync))
    db.commit()
    return {
        "results": results.rowcount,
        "decisions": decisions.rowcount,
        "sessions": sessions.rowcount,
    }


def main() -> None:
    configure_logging(get_settings().log_level)
    with SessionLocal() as db:
        log.info("purge_finished", **purge(db, datetime.now(UTC)))


if __name__ == "__main__":
    main()
