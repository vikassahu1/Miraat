import secrets
from datetime import UTC, datetime
from functools import lru_cache
from uuid import UUID

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session as DbSession
from sqlalchemy.orm.exc import StaleDataError

from app.instruments.registry import Instrument, load_instruments
from app.llm.client import LLMClient
from app.llm.fake import KeywordLLM
from app.llm.gemini import GeminiClient
from app.persistence import repositories
from app.persistence.crypto import Crypto
from app.persistence.db import get_db
from app.persistence.models import Session, User
from app.persistence.retention import ACCOUNT_SESSION_TTL, ANONYMOUS_SESSION_TTL
from app.settings import get_settings

SESSION_COOKIE = "miraat_session"
CSRF_COOKIE = "miraat_csrf"
CSRF_HEADER = "X-CSRF-Token"
SESSION_CHANGED = "The session changed in another request. Try again."
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@lru_cache
def get_crypto() -> Crypto:
    return Crypto(get_settings().fernet_keys)


@lru_cache
def get_instruments() -> dict[str, Instrument]:
    return load_instruments()


@lru_cache
def get_llm_client() -> LLMClient:
    settings = get_settings()
    if settings.llm_mode == "fake":
        if settings.app_env == "production":
            raise RuntimeError("LLM_MODE=fake is not allowed in production")
        return KeywordLLM()
    return GeminiClient(settings.gemini_api_key.get_secret_value())


def verify_csrf(request: Request) -> None:
    if request.method not in UNSAFE_METHODS:
        return
    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get(CSRF_HEADER)
    if not cookie or not header or not secrets.compare_digest(cookie, header):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing or invalid CSRF token")


def _now() -> datetime:
    return datetime.now(UTC)


def start_session(
    db: DbSession, response: Response, user_id: UUID | None = None, carrying: Session | None = None
) -> Session:
    """Creates the session (or moves `carrying` to a new id) and sets both cookies."""
    expires_at = _now() + (ACCOUNT_SESSION_TTL if user_id else ANONYMOUS_SESSION_TTL)
    if carrying is not None and carrying.user_id in (None, user_id):
        session = repositories.rotate_session(db, carrying, user_id=user_id, expires_at=expires_at)
    else:
        session = repositories.create_session(db, expires_at=expires_at, user_id=user_id)
    db.commit()
    max_age = int((expires_at - _now()).total_seconds())
    secure = get_settings().app_env != "development"
    response.set_cookie(
        SESSION_COOKIE,
        str(session.id),
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE,
        secrets.token_urlsafe(32),
        max_age=max_age,
        httponly=False,
        secure=secure,
        samesite="lax",
        path="/",
    )
    return session


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")


def existing_session(request: Request, db: DbSession = Depends(get_db)) -> Session | None:
    """The session named by the cookie, if it is still valid. Never creates one."""
    try:
        session_id = UUID(request.cookies.get(SESSION_COOKIE, ""))
    except ValueError:
        return None
    return repositories.get_live_session(db, session_id, _now())


def current_session(
    response: Response,
    session: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
) -> Session:
    return session or start_session(db, response)


def current_user(
    session: Session | None = Depends(existing_session), db: DbSession = Depends(get_db)
) -> User | None:
    if session is None or session.user_id is None:
        return None
    return repositories.get_user(db, session.user_id)


def require_user(user: User | None = Depends(current_user)) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return user


def owned_session(
    session_id: UUID,
    caller: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
) -> Session:
    """The caller's own session, or an older one of the account they are signed in to."""
    if caller is not None:
        if caller.id == session_id:
            return caller
        if caller.user_id is not None:
            if owned := repositories.get_session(db, session_id, caller.user_id):
                return owned
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")


def commit(db: DbSession) -> None:
    """Commits, turning a clash with a parallel request on the same session into a 409."""
    try:
        db.commit()
    except StaleDataError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, SESSION_CHANGED) from None
