import asyncio

import pytest

from app.domain.models import Category
from app.llm.fake import FakeLLMClient
from app.llm.pricing import CHEAP_MODEL, STRONG_MODEL
from app.llm.schemas import CategoryEvidence, TurnEvidence
from evals import clients
from evals.extractors import BART_LABELS, BartExtractor, evidence_from_scores, extract_strong
from evals.simulator import PersonaReply


class ModelSpy(FakeLLMClient):
    def __init__(self, *outcomes):
        super().__init__(*outcomes)
        self.models = []

    async def generate_structured(self, **request):
        self.models.append(request["model"])
        return await super().generate_structured(**request)


class FakeTriage:
    def __init__(self, scores):
        self._scores = scores

    def get_initial_hypotheses(self, text, num_hypotheses):
        return [{"category": label, "score": score} for label, score in self._scores.items()]


def _ask(llm, model="model"):
    return llm.generate_structured(
        schema=PersonaReply,
        system="",
        user="",
        model=model,
        prompt_id="simulator",
        prompt_version="1",
        timeout_s=1,
    )


def test_scores_above_the_floor_become_support_from_zero_to_one():
    evidence = evidence_from_scores(
        {Category.DEPRESSION: 1.0, Category.ANXIETY: 0.75, Category.TRAUMA: 0.5}
    )

    assert [(item.category, item.support) for item in evidence.evidence] == [
        (Category.DEPRESSION, 1.0),
        (Category.ANXIETY, 0.5),
    ]
    assert not evidence.off_topic


def test_no_score_above_the_floor_is_off_topic():
    evidence = evidence_from_scores({Category.DEPRESSION: 0.2})

    assert (evidence.evidence, evidence.off_topic) == ([], True)


def test_bart_extractor_maps_labels_back_to_categories():
    extractor = BartExtractor()
    extractor._triage = FakeTriage(
        {BART_LABELS[Category.ALCOHOL]: 0.9, BART_LABELS[Category.OCD]: 0.1}
    )

    extraction = asyncio.run(extractor("I drink most nights.", FakeLLMClient()))

    assert [item.category for item in extraction.evidence.evidence] == [Category.ALCOHOL]
    assert (extraction.calls, extraction.fallback_used) == ((), False)


def test_bart_extractor_fails_loudly_without_scores():
    extractor = BartExtractor()
    extractor._triage = FakeTriage({})

    with pytest.raises(RuntimeError):
        asyncio.run(extractor("I drink most nights.", FakeLLMClient()))


def test_strong_extraction_asks_the_strong_model():
    quote = "I drink most nights"
    found = CategoryEvidence(category=Category.ALCOHOL, support=1.0, quote=quote)
    llm = ModelSpy(TurnEvidence(evidence=[found], off_topic=False, ambiguous=False))

    extraction = asyncio.run(extract_strong(f"{quote}.", llm))

    assert llm.models == [STRONG_MODEL]
    assert extraction.evidence.evidence == [found]


def test_override_leaves_other_prompts_on_their_own_model():
    llm = ModelSpy(PersonaReply(answer="not really"))

    asyncio.run(
        _ask(clients.ModelOverrideClient(llm, "extract_evidence", STRONG_MODEL), CHEAP_MODEL)
    )

    assert llm.models == [CHEAP_MODEL]
