import pytest

from app.safety.rules import load_rules, match_rules

RULES = load_rules()


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: rule.id)
def test_each_example_triggers_its_rule(rule):
    result = match_rules(rule.example)

    assert rule.id in result.rule_ids
    assert result.level == rule.level


@pytest.mark.parametrize(
    "text",
    [
        "I am not going to kill myself",
        "I would never end my life",
        "I don't want to die",
        "I'm not suicidal",
    ],
)
def test_negated_risk_is_still_possible(text):
    assert match_rules(text).level == "possible"


@pytest.mark.parametrize(
    "text",
    [
        "I want to diiiie",
        "i want to KILLLL mysellf",
        "I wanna k1ll my$elf",
        "sucide is on my mind",
        "I can’t go on.",
        "self-harm",
        "I am not okay. I want to die",
    ],
)
def test_spelling_and_punctuation_do_not_hide_risk(text):
    assert match_rules(text).level != "none"


@pytest.mark.parametrize(
    "text",
    [
        "I have felt sad and worthless for weeks.",
        "This commute is killing me.",
        "My phone died and I was anxious.",
        "I hurt my knee and I can't sleep.",
        "I want to diet and feel better about myself.",
        "",
    ],
)
def test_neutral_text_matches_nothing(text):
    assert match_rules(text).level == "none"
