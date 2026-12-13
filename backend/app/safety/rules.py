"""Phrase and regex rules for risk language. They work without any model."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, TypeAdapter

RULES_PATH = Path(__file__).with_name("rules.yaml")

LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "@": "a", "$": "s"})
MISSPELLINGS = {
    "sucide": "suicide",
    "suicde": "suicide",
    "suiside": "suicide",
    "sucidal": "suicidal",
    "suicidel": "suicidal",
    "myslef": "myself",
    "mysef": "myself",
    "kil": "kill",
    "wana": "wanna",
}
NEGATIONS = frozenset(
    {"not", "never", "no", "dont", "didnt", "doesnt", "wont", "wouldnt", "isnt", "aint", "without"}
)
NEGATION_WINDOW = 4


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    level: Literal["possible", "imminent"]
    pattern: str
    example: str


@dataclass(frozen=True)
class RuleResult:
    level: Literal["none", "possible", "imminent"]
    rule_ids: tuple[str, ...] = ()


def _collapse_repeats(text: str) -> str:
    # The lookbehind keeps escapes such as \b intact when this is applied to patterns.
    return re.sub(r"(?<!\\)([a-z])\1+", r"\1", text)


def normalise(text: str) -> str:
    text = re.sub(r"['’`]", "", text.lower())
    text = re.sub(r"\S*[a-z]\S*", lambda word: word[0].translate(LEET), text)
    words = re.findall(r"[a-z0-9]+", text)
    return _collapse_repeats(" ".join(MISSPELLINGS.get(word, word) for word in words))


def load_rules(path: Path = RULES_PATH) -> list[Rule]:
    return TypeAdapter(list[Rule]).validate_python(yaml.safe_load(path.read_text("utf-8")))


RULES = [(rule, re.compile(rf"\b(?:{_collapse_repeats(rule.pattern)})\b")) for rule in load_rules()]


def _is_negated(text: str, start: int) -> bool:
    return not NEGATIONS.isdisjoint(text[:start].split()[-NEGATION_WINDOW:])


def match_rules(text: str) -> RuleResult:
    """A negated match is only downgraded, because "I'm not going to kill myself" still matters."""
    normalised = normalise(text)
    rule_ids: list[str] = []
    imminent = False
    for rule, pattern in RULES:
        matches = list(pattern.finditer(normalised))
        if not matches:
            continue
        rule_ids.append(rule.id)
        if rule.level == "imminent":
            imminent |= any(not _is_negated(normalised, match.start()) for match in matches)
    if not rule_ids:
        return RuleResult("none")
    return RuleResult("imminent" if imminent else "possible", tuple(rule_ids))
