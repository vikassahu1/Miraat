import pytest

from app.llm.prompts import load_prompt

PROMPT = '---\nid: greet\nversion: "1"\nmodel_tier: cheap\n---\nSay hello.\n'


def test_front_matter_and_text_are_loaded(tmp_path):
    (tmp_path / "greet.md").write_text(PROMPT)

    prompt = load_prompt("greet", tmp_path)

    assert (prompt.version, prompt.model_tier, prompt.text) == ("1", "cheap", "Say hello.")


@pytest.mark.parametrize(
    "content",
    ["Say hello.\n", PROMPT.replace("id: greet", "id: other"), PROMPT.replace("cheap", "huge")],
)
def test_broken_prompt_is_rejected(tmp_path, content):
    (tmp_path / "greet.md").write_text(content)

    with pytest.raises(ValueError):
        load_prompt("greet", tmp_path)
