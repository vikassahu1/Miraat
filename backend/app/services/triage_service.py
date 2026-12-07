
import structlog
from transformers import pipeline

log = structlog.get_logger()

class TriageService:
    def __init__(self, categories: list[str]):
        """
        Initializes the Triage Service.
        
        Args:
            categories: The list of your 13 broad category names.
        """
        self.candidate_labels = categories
        try:
            # This model will be downloaded from Hugging Face the first time.
            self.classifier = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")
        except Exception:
            self.classifier = None
            log.error("triage_model_load_failed", exc_info=True)


    def get_initial_hypotheses(self, text: str, num_hypotheses: int = 3) -> list[dict]:
        """
        Args:
            text: The concatenated text from the priming conversation.
            num_hypotheses: The number of top categories to return.
            
        Returns:
            A list of dictionaries, e.g., [{'category': 'Anxiety Disorders', 'score': 0.92}, ...]
        """
        if not self.classifier:
            # Fallback if the model failed to load
            return []

        results = self.classifier(text, self.candidate_labels, multi_label=True)
        
        # Combine labels and scores into a list of dictionaries
        hypotheses = [
            {"category": label, "score": score}
            for label, score in zip(results['labels'], results['scores'])
        ]
        
        # Return the top N hypotheses
        return hypotheses[:num_hypotheses]
