import json

import pytest
import structlog

from app.observability.logging import USER_TEXT_KEYS, configure_logging


@pytest.fixture
def log(capsys):
    configure_logging("INFO")
    yield structlog.get_logger()
    structlog.reset_defaults()


@pytest.mark.parametrize("key", sorted(USER_TEXT_KEYS))
def test_user_text_never_reaches_the_output(log, capsys, key):
    log.info("turn", session_id="s1", **{key: "secret text"}, turns=[{key: "secret text"}])

    output = capsys.readouterr().out
    assert "secret text" not in output
    assert json.loads(output)["session_id"] == "s1"


def test_exception_is_logged_without_its_message(log, capsys):
    try:
        raise ValueError("secret text")
    except ValueError:
        log.error("failed", exc_info=True)

    output = capsys.readouterr().out
    assert "secret text" not in output
    assert json.loads(output)["error_type"] == "ValueError"
