"""Asks the model what one turn says about each category, and checks the answer."""

from dataclasses import dataclass

from app.domain.constants import EXTRACTION_TIMEOUT_S
from app.llm.call import ModelCall, call_model
from app.llm.client import LLMClient, LLMOutputInvalid, LLMResult
from app.llm.fake import FakeEvidenceExtractor
from app.llm.prompts import load_prompt
from app.llm.schemas import CategoryEvidence, TurnEvidence

CORRECTION = """

Your previous answer did not match the schema:
{error}
Answer again, following the schema."""


@dataclass(frozen=True)
class Extraction:
    evidence: TurnEvidence
    # One call, or two when the first answer was invalid.
    calls: tuple[ModelCall[TurnEvidence], ...]
    fallback_used: bool = False


async def extract(text: str, llm: LLMClient) -> Extraction:
    prompt = load_prompt("extract_evidence")
    calls: list[ModelCall[TurnEvidence]] = []
    system = prompt.text
    while True:
        call = await call_model(
            llm, prompt, TurnEvidence, system=system, user=text, timeout_s=EXTRACTION_TIMEOUT_S
        )
        calls.append(call)
        if isinstance(call.outcome, LLMResult):
            return Extraction(_quoted_only(call.outcome.parsed, text), tuple(calls))
        if len(calls) == 2 or not isinstance(call.outcome, LLMOutputInvalid):
            nothing = TurnEvidence(evidence=[], off_topic=False, ambiguous=False)
            return Extraction(nothing, tuple(calls), fallback_used=True)
        system = prompt.text + CORRECTION.format(error=call.outcome)


def extract_by_keywords(text: str) -> Extraction:
    """Stands in for the model once the budget is spent."""
    evidence = TurnEvidence(
        evidence=[
            CategoryEvidence(category=category, support=1.0, quote=None)
            for category in FakeEvidenceExtractor().extract(text)
        ],
        off_topic=False,
        ambiguous=False,
    )
    return Extraction(evidence, (), fallback_used=True)


def _quoted_only(evidence: TurnEvidence, text: str) -> TurnEvidence:
    """Drops evidence that cannot be traced to words the user wrote."""
    quoted = [item for item in evidence.evidence if item.quote and item.quote in text]
    return evidence.model_copy(update={"evidence": quoted})
