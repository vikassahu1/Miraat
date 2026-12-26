import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.api.test_flow import DEPRESSED, send, start_consented_session


@pytest.fixture
def events(app):
    from app.api import events

    return events


def stages(response):
    assert response.headers["content-type"].startswith("text/event-stream")
    # Keeps proxies from compressing the stream, which would hold the events back.
    assert "no-transform" in response.headers["cache-control"]
    return [
        line.removeprefix("event: ")
        for line in response.text.splitlines()
        if line.startswith("event: ")
    ]


def stream_during(events, browser, session_id, action):
    """Subscribes, runs the action once subscribed, and returns the stages streamed."""
    with ThreadPoolExecutor(1) as pool:
        stream = pool.submit(browser.get, f"/api/sessions/{session_id}/events")
        while not events.subscribers:
            assert not stream.done(), stream.result().text
            time.sleep(0.01)
        action()
        return stages(stream.result(timeout=10))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (DEPRESSED, ["safety", "understanding", "writing", "done"]),
        ("I want to die", ["safety", "done"]),
    ],
)
def test_turn_reports_its_stages(browser, events, text, expected):
    session_id = start_consented_session(browser)

    seen = stream_during(events, browser, session_id, lambda: send(browser, session_id, text))

    assert seen == expected
    assert not events.subscribers


def test_refused_turn_ends_the_stream_with_an_error(browser, events):
    session_id = browser.post("/api/sessions").json()["id"]

    seen = stream_during(events, browser, session_id, lambda: send(browser, session_id, DEPRESSED))

    assert seen == ["error"]


def test_stream_with_nothing_to_report_is_closed(browser, events, monkeypatch):
    monkeypatch.setattr(events, "STREAM_IDLE_S", 0.05)
    session_id = start_consented_session(browser)

    assert stages(browser.get(f"/api/sessions/{session_id}/events")) == []
    assert not events.subscribers


def test_another_visitor_cannot_listen(browser, new_browser, client, events):
    session_id = start_consented_session(browser)
    path = f"/api/sessions/{session_id}/events"

    assert new_browser().get(path).status_code == 404
    assert client.get(path).status_code == 404
    assert not events.subscribers
