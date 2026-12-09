from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session as DbSession

NOW = datetime(2026, 12, 8, 12, tzinfo=UTC)


def make_session(db, *, expires_in, user=None):
    from app.persistence.models import Session

    session = Session(user_id=user.id if user else None, expires_at=NOW + expires_in)
    db.add(session)
    db.flush()
    return session


def make_result(db, session, *, age, user=None):
    from app.persistence.models import Result

    result = Result(
        session_id=session.id,
        user_id=user.id if user else None,
        instrument_id="phq9",
        instrument_version="1.0.0",
        score=1,
        band="minimal",
        report_enc="x",
        created_at=NOW - age,
    )
    db.add(result)
    return result


def test_expired_sessions_go_with_their_children_and_fresh_ones_stay(sqlite_engine):
    from app.jobs.purge import purge
    from app.persistence.models import Decision, Session, Turn

    with DbSession(sqlite_engine) as db:
        expired = make_session(db, expires_in=-timedelta(minutes=1))
        fresh = make_session(db, expires_in=timedelta(hours=1))
        for session in (expired, fresh):
            db.add(Turn(session_id=session.id, turn_no=1, role="user", content_enc="x", key_id="k"))
            db.add(Decision(session_id=session.id, turn_no=1, stage="safety", valid=True))
        db.commit()

        counts = purge(db, NOW)

        assert counts["sessions"] == 1
        assert [s.id for s in db.query(Session)] == [fresh.id]
        assert [t.session_id for t in db.query(Turn)] == [fresh.id]
        assert [d.session_id for d in db.query(Decision)] == [fresh.id]


def test_results_follow_their_own_retention_limits(sqlite_engine):
    from app.jobs.purge import purge
    from app.persistence.models import Result, User

    with DbSession(sqlite_engine) as db:
        user = User(email="a@example.com", password_hash="x")
        db.add(user)
        db.flush()
        session = make_session(db, expires_in=timedelta(days=200), user=user)
        keep = [
            make_result(db, session, age=timedelta(hours=23)),
            make_result(db, session, age=timedelta(days=179), user=user),
        ]
        make_result(db, session, age=timedelta(hours=25))
        make_result(db, session, age=timedelta(days=181), user=user)
        db.commit()
        keep_ids = {r.id for r in keep}

        counts = purge(db, NOW)

        assert counts["results"] == 2
        assert {r.id for r in db.query(Result)} == keep_ids


def test_old_decision_logs_are_deleted(sqlite_engine):
    from app.jobs.purge import purge
    from app.persistence.models import Decision

    with DbSession(sqlite_engine) as db:
        session = make_session(db, expires_in=timedelta(days=5))
        for age in (timedelta(days=29), timedelta(days=31)):
            db.add(
                Decision(
                    session_id=session.id,
                    turn_no=1,
                    stage="safety",
                    valid=True,
                    created_at=NOW - age,
                )
            )
        db.commit()

        counts = purge(db, NOW)

        assert counts["decisions"] == 1
        assert db.query(Decision).count() == 1


def test_a_run_with_nothing_expired_deletes_nothing(sqlite_engine):
    from app.jobs.purge import purge

    with DbSession(sqlite_engine) as db:
        make_session(db, expires_in=timedelta(hours=1))
        db.commit()

        assert purge(db, NOW) == {"results": 0, "decisions": 0, "sessions": 0}
