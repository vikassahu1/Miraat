# app/services/assessment_service.py
from app.instruments.registry import Instrument
from app.instruments.scoring import score
from app.services.schemas import SessionData, AssessmentReport
from app.services.report_service import FinalReportService

import structlog

log = structlog.get_logger()

# Drug_Use_Disorders is left out until the DAST-10 owners give permission to use it.
INSTRUMENT_BY_SUBCATEGORY = {
    "Major_Depressive_Disorder": "phq9",
    "Generalized_Anxiety_Disorder": "gad7",
    "Post_Traumatic_Stress_Disorder": "pcl5",
    "Alcohol_Use_Disorder": "audit",
}


class AssessmentService:
    def __init__(self, instruments: dict[str, Instrument], report_service: FinalReportService):
        self.instruments = instruments
        self.report_service = report_service

    def get_instrument_for_category(self, final_category: str) -> Instrument | None:
        instrument_id = INSTRUMENT_BY_SUBCATEGORY.get(final_category)
        return self.instruments[instrument_id] if instrument_id else None

    def score_and_conclude_assessment(self, session_data: SessionData, answers: dict[str, int]) -> SessionData:
        """
        Score the assessment and generate the final report
        """
        instrument = self.get_instrument_for_category(session_data.final_category)
        if instrument is None:
            raise ValueError("No questionnaire for this category")
        result = score(instrument, answers)

        session_data.assessment_data = AssessmentReport(
            test_name=instrument.name,
            answers=answers,
            final_score=result.total,
            interpretation=result.band.summary,
            safety_flags=result.safety_flags,
            narrative_report=None  # Will be filled by report service
        )

        # Generate the final report using report service
        final_report = self.report_service.generate_final_report(session_data)
        session_data.assessment_data.narrative_report = final_report
        session_data.status = "complete"

        log.info("assessment_scored", session_id=session_data.session_id)
        return session_data
