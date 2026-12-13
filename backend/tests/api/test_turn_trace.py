import pytest

from app.settings import get_settings
from tests.api.test_flow import send, start_consented_session

SECRET = "zebracorn"
TEXT = f"I have felt sad and worthless since the {SECRET} left."


def take_turn(browser):
    session_id = start_consented_session(browser)
    assert send(browser, session_id, TEXT).status_code == 200
    return session_id


def test_turn_is_one_trace_with_a_span_per_stage(exported, browser):
    take_turn(browser)

    spans, _ = exported()

    assert {span.name for span in spans} == {
        "turn",
        "redact",
        "safety.rules",
        "safety.llm",
        "extract.evidence",
        "belief.update",
        "policy",
        "question",
        "question.write",
    }
    assert len({span.context.trace_id for span in spans}) == 1


@pytest.mark.parametrize("demo_mode", [False, True])
def test_turn_sends_text_only_in_demo_mode(exported, browser, monkeypatch, demo_mode):
    monkeypatch.setattr(get_settings(), "demo_mode", demo_mode)

    session_id = take_turn(browser)

    _, sent = exported()
    assert (SECRET in sent) is demo_mode
    assert session_id not in sent
