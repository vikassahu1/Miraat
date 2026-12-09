import pytest

LOGIN = {"email": "a@example.com", "password": "a long enough password"}


@pytest.fixture
def csrf_cookie(client):
    client.get("/api/auth/me")
    return client.cookies.get("miraat_csrf")


def test_post_without_a_token_is_refused(client, csrf_cookie):
    assert client.post("/api/auth/login", json=LOGIN).status_code == 403


def test_post_with_a_wrong_token_is_refused(client, csrf_cookie):
    response = client.post("/api/auth/login", json=LOGIN, headers={"X-CSRF-Token": "wrong"})

    assert response.status_code == 403


def test_post_with_no_cookie_is_refused(client):
    response = client.post("/api/auth/login", json=LOGIN, headers={"X-CSRF-Token": "anything"})

    assert response.status_code == 403


def test_matching_token_gets_past_the_check(client, csrf_cookie):
    response = client.post("/api/auth/login", json=LOGIN, headers={"X-CSRF-Token": csrf_cookie})

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/auth/signup"),
        ("POST", "/api/auth/logout"),
        ("DELETE", "/api/me"),
        ("DELETE", "/api/me/results/00000000-0000-0000-0000-000000000000"),
    ],
)
def test_every_unsafe_route_checks_the_token(client, csrf_cookie, method, path):
    assert client.request(method, path).status_code == 403


def test_reads_need_no_token(client, csrf_cookie):
    assert client.get("/api/auth/me").status_code == 200
