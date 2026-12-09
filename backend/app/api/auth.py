from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.api.deps import (
    clear_session_cookies,
    current_session,
    current_user,
    existing_session,
    start_session,
    verify_csrf,
)
from app.api.limiter import limiter
from app.persistence import repositories
from app.persistence.db import get_db
from app.persistence.models import Session, User

router = APIRouter(prefix="/api/auth", tags=["Auth"], dependencies=[Depends(verify_csrf)])

hasher = PasswordHasher()
# Checked when the email is unknown, so a miss takes as long as a wrong password.
UNKNOWN_USER_HASH = hasher.hash("unknown-user")
BAD_LOGIN = HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class SignupRequest(LoginRequest):
    password: str = Field(min_length=10, max_length=128)


class AccountStatus(BaseModel):
    authenticated: bool
    email: str | None = None


def _password_matches(user: User | None, password: str) -> bool:
    try:
        return hasher.verify(user.password_hash if user else UNKNOWN_USER_HASH, password)
    except (VerificationError, InvalidHashError):
        return False


@router.get("/me")
def whoami(
    _session: Session = Depends(current_session), user: User | None = Depends(current_user)
) -> AccountStatus:
    """Also hands the browser its session and CSRF cookies, which sign-in needs first."""
    return AccountStatus(authenticated=user is not None, email=user.email if user else None)


@router.post("/signup", status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def signup(
    request: Request,
    body: SignupRequest,
    response: Response,
    session: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
) -> AccountStatus:
    email = body.email.lower()
    try:
        user = repositories.create_user(db, email=email, password_hash=hasher.hash(body.password))
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An account with this email already exists"
        ) from None
    start_session(db, response, user_id=user.id, carrying=session)
    return AccountStatus(authenticated=True, email=user.email)


@router.post("/login")
@limiter.limit("5/minute")
def login(
    request: Request,
    body: LoginRequest,
    response: Response,
    session: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
) -> AccountStatus:
    user = repositories.get_user_by_email(db, body.email.lower())
    if not _password_matches(user, body.password) or user is None:
        raise BAD_LOGIN
    start_session(db, response, user_id=user.id, carrying=session)
    return AccountStatus(authenticated=True, email=user.email)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    session: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
) -> None:
    if session is not None:
        # The new id is never given out, so the old cookie stops working.
        repositories.rotate_session(
            db, session, user_id=session.user_id, expires_at=session.expires_at
        )
        db.commit()
    clear_session_cookies(response)
