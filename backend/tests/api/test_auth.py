from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy import select

PASSWORD = "a long enough password"


def signup(browser, email="a@example.com", password=PASSWORD):
    return browser.post("/api/auth/signup", json={"email": email, "password": password})


def login(browser, email="a@example.com", password=PASSWORD):
    return browser.post("/api/auth/login", json={"email": email, "password": password})


def session_cookie(browser):
    return browser.cookies.get("miraat_session")


def test_anonymous_visitor_gets_a_session_and_csrf_cookie(client):
    response = client.get("/api/auth/me")

    assert response.json() == {"authenticated": False, "email": None}
    cookies = {c.split("=")[0]: c for c in response.headers.get_list("set-cookie")}
    assert "HttpOnly" in cookies["miraat_session"]
    assert "SameSite=lax" in cookies["miraat_session"]
    assert "HttpOnly" not in cookies["miraat_csrf"]


def test_cookies_are_secure_outside_development(client, monkeypatch):
    from app.api import deps

    monkeypatch.setattr(deps, "get_settings", lambda: SimpleNamespace(app_env="production"))

    response = client.get("/api/auth/me")

    assert all("Secure" in cookie for cookie in response.headers.get_list("set-cookie"))


def test_signup_signs_in_and_stores_an_argon2id_hash(browser, db):
    from app.persistence.models import User

    response = signup(browser, email="A@Example.com")

    assert response.status_code == 201
    assert response.json() == {"authenticated": True, "email": "a@example.com"}
    assert browser.get("/api/auth/me").json()["email"] == "a@example.com"
    assert db.scalar(select(User.password_hash)).startswith("$argon2id$")


@pytest.mark.parametrize(
    "body",
    [
        {"email": "a@example.com", "password": "too short"},
        {"email": "not-an-email", "password": PASSWORD},
        {"email": "a@example.com", "password": "x" * 129},
    ],
    ids=["short password", "bad email", "huge password"],
)
def test_signup_validates_input(browser, body):
    assert browser.post("/api/auth/signup", json=body).status_code == 422


def test_signup_with_a_taken_email_is_refused(browser, new_browser):
    signup(browser)

    assert signup(new_browser()).status_code == 409


def test_wrong_password_and_unknown_email_look_the_same(browser):
    signup(browser)
    other = browser.__class__(browser.app)
    other.get("/api/auth/me")

    wrong_password = login(other, password="not the password")
    unknown_email = login(other, email="nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.json()["detail"] == "Email or password is incorrect"


def test_login_rotates_the_session_id(browser, new_browser, db):
    from app.persistence.models import Session

    signup(browser)
    second = new_browser()
    before = session_cookie(second)

    assert login(second).status_code == 200

    assert session_cookie(second) != before
    assert db.get(Session, UUID(before)) is None
    assert second.get("/api/auth/me").json()["authenticated"] is True


def test_signup_claims_the_anonymous_session(browser, db):
    from app.persistence.crypto import Crypto
    from app.persistence.models import Session, Turn
    from app.persistence.repositories import add_turn
    from app.settings import get_settings

    anonymous_id = UUID(session_cookie(browser))
    add_turn(db, Crypto(get_settings().fernet_keys), anonymous_id, "user", "hello")
    db.commit()

    signup(browser)

    turn = db.scalar(select(Turn))
    session = db.get(Session, turn.session_id)
    assert turn.session_id != anonymous_id
    assert str(turn.session_id) == session_cookie(browser)
    assert session.user_id is not None


def test_logging_in_as_someone_else_keeps_the_first_users_data_apart(browser, new_browser, db):
    from app.persistence.models import Result, Session

    signup(browser, email="a@example.com")
    a_session = db.scalar(select(Session).where(Session.user_id.is_not(None)))
    db.add(
        Result(
            session_id=a_session.id,
            user_id=a_session.user_id,
            instrument_id="phq9",
            instrument_version="1.0.0",
            score=3,
            band="minimal",
            report_enc="x",
        )
    )
    db.commit()
    signup(new_browser(), email="b@example.com")
    other = browser.__class__(browser.app)
    other.cookies.set("miraat_session", session_cookie(browser))
    other.cookies.set("miraat_csrf", browser.cookies.get("miraat_csrf"))

    login(other, email="b@example.com")

    assert db.scalar(select(Result.user_id)) == a_session.user_id


def test_logout_ends_the_session_for_good(browser):
    signup(browser)
    old_cookie = session_cookie(browser)

    assert browser.post("/api/auth/logout").status_code == 204

    assert browser.get("/api/me/results").status_code == 401
    browser.cookies.set("miraat_session", old_cookie)
    assert browser.get("/api/me/results").status_code == 401


def test_an_expired_session_is_replaced(browser, db):
    from app.persistence.models import Session

    old_cookie = session_cookie(browser)
    db.execute(
        Session.__table__.update().values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    db.commit()

    browser.get("/api/auth/me")

    assert session_cookie(browser) != old_cookie


@pytest.mark.parametrize("path", ["/api/auth/login", "/api/auth/signup"])
def test_sign_in_attempts_are_rate_limited(browser, path):
    body = {"email": "a@example.com", "password": PASSWORD}

    codes = [browser.post(path, json=body).status_code for _ in range(6)]

    assert codes[-1] == 429
    assert 429 not in codes[:5]
