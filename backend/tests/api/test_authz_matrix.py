import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

PASSWORD = "a long enough password"


@pytest.fixture
def people(new_browser, db):
    """Two signed-in users who each own one result and one transcript line."""
    from app.persistence.crypto import Crypto
    from app.persistence.models import Result, Session, User
    from app.persistence.repositories import add_turn
    from app.settings import get_settings

    crypto = Crypto(get_settings().fernet_keys)
    people = {}
    for name in ("a", "b"):
        browser = new_browser()
        email = f"{name}@example.com"
        browser.post("/api/auth/signup", json={"email": email, "password": PASSWORD})
        user = db.query(User).filter_by(email=email).one()
        session = db.query(Session).filter_by(user_id=user.id).one()
        add_turn(db, crypto, session.id, "user", f"{name} private words")
        result = Result(
            session_id=session.id,
            user_id=user.id,
            instrument_id="phq9",
            instrument_version="1.0.0",
            score=4,
            band="minimal",
            report_enc=crypto.encrypt(f"{name} report"),
        )
        db.add(result)
        db.commit()
        people[name] = SimpleNamespace(browser=browser, user_id=user.id, result_id=result.id)
    return SimpleNamespace(**people)


ANONYMOUS_ROUTES = [
    ("GET", "/api/me/results"),
    ("DELETE", f"/api/me/results/{uuid4()}"),
    ("DELETE", "/api/me"),
    ("GET", "/api/me/export"),
]


@pytest.mark.parametrize(("method", "path"), ANONYMOUS_ROUTES)
def test_anonymous_visitor_is_turned_away(browser, method, path):
    assert browser.request(method, path).status_code == 401


@pytest.mark.parametrize(("method", "path"), ANONYMOUS_ROUTES)
def test_visitor_with_no_cookies_is_turned_away(client, method, path):
    assert client.request(method, path).status_code in (401, 403)


def test_owner_lists_only_their_own_results(people):
    results = people.a.browser.get("/api/me/results")

    assert results.status_code == 200
    assert [r["id"] for r in results.json()] == [str(people.a.result_id)]


def test_other_users_result_is_not_found_and_survives(people, db):
    from app.persistence.models import Result

    response = people.a.browser.delete(f"/api/me/results/{people.b.result_id}")

    assert response.status_code == 404
    assert db.get(Result, people.b.result_id) is not None


def test_owner_deletes_their_result(people, db):
    from app.persistence.models import Result

    response = people.a.browser.delete(f"/api/me/results/{people.a.result_id}")

    assert response.status_code == 204
    assert db.get(Result, people.a.result_id) is None
    assert db.get(Result, people.b.result_id) is not None


def test_export_holds_only_the_owners_data(people):
    response = people.a.browser.get("/api/me/export")

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "a@example.com"
    assert [t["content"] for s in body["sessions"] for t in s["turns"]] == ["a private words"]
    assert [r["report"] for r in body["results"]] == ["a report"]
    assert "b private words" not in response.text


def test_deleting_the_account_removes_all_of_its_data_only(people, db):
    from app.persistence.models import Result, Session, Turn, User

    response = people.a.browser.delete("/api/me")

    assert response.status_code == 204
    assert db.get(User, people.a.user_id) is None
    assert db.query(Session).filter_by(user_id=people.a.user_id).count() == 0
    assert db.query(Result).filter_by(user_id=people.a.user_id).count() == 0
    assert db.query(Turn).count() == 1
    assert db.get(User, people.b.user_id) is not None
    assert people.a.browser.get("/api/me/results").status_code == 401


def test_no_route_takes_an_owner_from_the_client(app):
    schema = json.dumps(app.openapi())

    for name in ("username", "user_name", "user_id"):
        assert f'"{name}"' not in schema
