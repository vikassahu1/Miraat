"""The evidence extractors the benchmark compares, all with the shape of `app.domain.evidence`.

BART maps zero-shot scores to support: a category scoring at or below `BART_FLOOR` gives no
evidence, and scores above it scale linearly from 0 at the floor to 1 at a score of 1. A turn
where no category clears the floor counts as off topic. BART gives no quotes.

The app does not use BART, so its packages are not installed. To run it, from `backend/`:
`uv run --with torch==2.5.1 --with transformers==4.46.3 python -m evals.run ...`
"""

import asyncio
import threading
from collections.abc import Awaitable, Callable
from typing import Any

from app.domain.evidence import Extraction, extract
from app.domain.models import Category
from app.llm.client import LLMClient
from app.llm.pricing import STRONG_MODEL
from app.llm.schemas import CategoryEvidence, TurnEvidence
from evals.clients import ModelOverrideClient

Extractor = Callable[[str, LLMClient], Awaitable[Extraction]]

BART_FLOOR = 0.5
BART_LABELS: dict[Category, str] = {
    Category.DEPRESSION: "depression or low mood",
    Category.ANXIETY: "anxiety or constant worry",
    Category.TRAUMA: "trauma or a frightening past event",
    Category.ALCOHOL: "alcohol use",
    Category.DRUG_USE: "drug use",
    Category.BIPOLAR: "extreme mood swings",
    Category.SOCIAL_ANXIETY: "fear of social situations",
    Category.OCD: "obsessions or compulsions",
    Category.EATING: "eating, food or body weight",
    Category.PSYCHOSIS: "hearing voices or losing touch with reality",
    Category.PERSONALITY: "unstable relationships and self-image",
    Category.NEURODEVELOPMENTAL: "attention problems or autism",
    Category.IMPULSE_CONTROL: "anger outbursts or losing control",
}


async def extract_strong(text: str, llm: LLMClient) -> Extraction:
    """The app's own extraction, with the strong model in place of the cheap one."""
    return await extract(text, ModelOverrideClient(llm, "extract_evidence", STRONG_MODEL))


def evidence_from_scores(scores: dict[Category, float]) -> TurnEvidence:
    evidence = [
        CategoryEvidence(
            category=category, support=(score - BART_FLOOR) / (1 - BART_FLOOR), quote=None
        )
        for category, score in scores.items()
        if score > BART_FLOOR
    ]
    return TurnEvidence(evidence=evidence, off_topic=not evidence, ambiguous=False)


class BartExtractor:
    """Loads the model on first use, so other configs never need torch."""

    def __init__(self) -> None:
        self._triage: Any = None
        # One thread at a time: the model is loaded once and runs on the CPU anyway.
        self._lock = threading.Lock()

    async def __call__(self, text: str, llm: LLMClient) -> Extraction:
        scores = await asyncio.to_thread(self._scores, text)
        return Extraction(evidence_from_scores(scores), calls=())

    def _scores(self, text: str) -> dict[Category, float]:
        with self._lock:
            if self._triage is None:
                from evals.baselines.bart import TriageService

                self._triage = TriageService(list(BART_LABELS.values()))
            hypotheses = self._triage.get_initial_hypotheses(text, len(BART_LABELS))
        if not hypotheses:
            raise RuntimeError("BART gave no scores; its model did not load")
        by_label = {label: category for category, label in BART_LABELS.items()}
        return {by_label[item["category"]]: item["score"] for item in hypotheses}
