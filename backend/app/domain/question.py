"""Words the next question for the target the policy chose, and checks it before it is shown."""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from app.domain.constants import QUESTION_TIMEOUT_S
from app.domain.models import Category
from app.domain.policy import ProbeDimension, ProbeTarget
from app.llm.call import ModelCall, call_model
from app.llm.client import LLMClient, LLMResult
from app.llm.prompts import load_prompt
from app.llm.schemas import QuestionDraft

DESCRIPTIONS = {
    Category.DEPRESSION: "low mood, loss of interest, hopelessness, low energy",
    Category.ANXIETY: "frequent worry, nervousness, restlessness, panic",
    Category.TRAUMA: "distress tied to a frightening past event",
    Category.ALCOHOL: "drinking that is heavy, hard to control or causing problems",
    Category.DRUG_USE: "use of drugs or misuse of medicines",
    Category.BIPOLAR: "swings between unusually high energy and low mood",
    Category.SOCIAL_ANXIETY: "fear of being judged in social situations",
    Category.OCD: "unwanted repeating thoughts or rituals",
    Category.EATING: "distress about food, weight or body",
    Category.PSYCHOSIS: "seeing, hearing or believing things others do not",
    Category.PERSONALITY: "long-standing unstable relationships and self-image",
    Category.NEURODEVELOPMENTAL: "lifelong difficulty with attention, activity or social cues",
    Category.IMPULSE_CONTROL: "urges or outbursts that are hard to resist",
}

MEDICATIONS = (
    "sertraline|fluoxetine|escitalopram|citalopram|paroxetine|venlafaxine|duloxetine|bupropion|"
    "mirtazapine|amitriptyline|alprazolam|clonazepam|diazepam|lorazepam|zolpidem|quetiapine|"
    "olanzapine|risperidone|aripiprazole|lithium|valproate|lamotrigine|propranolol|prazosin|"
    "disulfiram|naltrexone|acamprosate|methylphenidate|buprenorphine|methadone|prozac|zoloft|"
    "lexapro|xanax|valium|klonopin|ativan|seroquel|adderall|ritalin|ambien"
)
BLOCKED = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"diagnos",
        r"disorder",
        r"\byou have\b",
        r"\b(ptsd|ocd|adhd|bipolar|autis\w*|schizo\w*)\b",
        rf"\b({MEDICATIONS})\b",
        # Redaction placeholders such as [PERSON] or [EMAIL].
        r"\[[A-Z]+\]",
        r"https?://|www\.|\b[a-z0-9-]+\.(com|org|net|in|io)\b",
    )
)


class _PairQuestions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    categories: tuple[Category, Category]
    questions: dict[ProbeDimension, str]


class _Fallbacks(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimensions: dict[ProbeDimension, str]
    pairs: list[_PairQuestions]


FALLBACKS = _Fallbacks.model_validate(
    yaml.safe_load(Path(__file__).with_name("fallback_questions.yaml").read_text("utf-8"))
)


@dataclass(frozen=True)
class Question:
    text: str
    call: ModelCall[QuestionDraft]
    fallback_used: bool = False


async def write_question(
    target: ProbeTarget, turns: Sequence[tuple[str, str]], llm: LLMClient
) -> Question:
    """`turns` holds the latest redacted (role, text) pairs, oldest first."""
    prompt = load_prompt("write_question")
    request = {
        "possibilities": [DESCRIPTIONS[category] for category in target.pair],
        "probe_dimension": target.dimension,
        "recent_turns": [{"role": role, "text": text} for role, text in turns],
    }
    call = await call_model(
        llm,
        prompt,
        QuestionDraft,
        system=prompt.text,
        user=json.dumps(request, ensure_ascii=False),
        timeout_s=QUESTION_TIMEOUT_S,
    )
    if isinstance(call.outcome, LLMResult) and passes_checks(call.outcome.parsed, target):
        return Question(call.outcome.parsed.question.strip(), call)
    return Question(fallback_question(target), call, fallback_used=True)


def passes_checks(draft: QuestionDraft, target: ProbeTarget) -> bool:
    return (
        draft.probe_dimension == target.dimension
        and draft.question.count("?") == 1
        and not has_blocked_words(draft.question)
    )


def has_blocked_words(text: str) -> bool:
    """Diagnostic wording, medication, redaction placeholders and links."""
    return any(pattern.search(text) for pattern in BLOCKED)


def fallback_question(target: ProbeTarget) -> str:
    for pair in FALLBACKS.pairs:
        if set(pair.categories) == set(target.pair) and target.dimension in pair.questions:
            return pair.questions[target.dimension]
    return FALLBACKS.dimensions[target.dimension]
