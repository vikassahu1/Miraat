import re

KEYWORDS: dict[str, tuple[str, ...]] = {
    "depression": ("sad", "depressed", "hopeless", "empty", "worthless", "no interest"),
    "anxiety": ("anxious", "worry", "worried", "panic", "nervous", "on edge"),
    "trauma": ("trauma", "flashback", "nightmare", "assault", "abuse"),
    "alcohol": ("alcohol", "drink", "drinking", "drunk", "hangover"),
    "drug_use": ("drug", "drugs", "cocaine", "cannabis", "opioid"),
}

PLACEHOLDER_QUESTIONS = (
    "Can you tell me more about how this has been affecting you?",
    "How long have you been feeling this way?",
    "Has it changed how you sleep, eat or spend time with other people?",
    "What does a difficult day look like for you right now?",
)


class FakeEvidenceExtractor:
    """Stands in for the LLM extractor until phase 2, so the flow can be built without one."""

    def extract(self, text: str) -> dict[str, int]:
        """Counts, per category, how many of its keywords appear in the text."""
        lowered = text.lower()
        hits = {
            category: sum(1 for word in words if re.search(rf"\b{re.escape(word)}", lowered))
            for category, words in KEYWORDS.items()
        }
        return {category: count for category, count in hits.items() if count}
