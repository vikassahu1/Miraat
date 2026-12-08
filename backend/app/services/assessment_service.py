# app/services/assessment_service.py
from app.instruments.registry import Instrument
from app.instruments.scoring import score
from app.services.schemas import SessionData, AssessmentReport
from app.services.report_service import FinalReportService
from app.services.security_service import EncryptionService
from app.persistence.models import TestHistory
from copy import deepcopy
import json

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
    def __init__(self, instruments: dict[str, Instrument], report_service: FinalReportService, db_session, encryption_service: EncryptionService):
        self.instruments = instruments
        self.report_service = report_service
        self.db = db_session
        self.encryption_service = encryption_service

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


    def save_assessment_history(self, username: str, final_assessment_result: SessionData) -> bool:
            """
            Encrypts sensitive fields within the session data and saves the complete
            assessment history to the database as a JSONB object.
            """
            try:

                # 1. Create a deep copy of the result object to avoid side effects.
                # We don't want to encrypt the object that's being sent back to the user's UI.
                data_to_save = deepcopy(final_assessment_result)

                # 2. Identify and encrypt the sensitive fields WITHIN the object.
                # a) Encrypt the conversation history
                encrypted_history = []
                for turn in data_to_save.conversation_history:
                    encrypted_content = self.encryption_service.encrypt_data(turn.content)
                    encrypted_history.append({"role": turn.role, "content": encrypted_content})
                data_to_save.conversation_history = encrypted_history

                # b) Encrypt the final narrative report and the session data
                encrypted_report_str = ""

                if data_to_save.assessment_data and data_to_save.assessment_data.narrative_report:
                    report_string = data_to_save.assessment_data.narrative_report.model_dump_json()
                    encrypted_report_str = self.encryption_service.encrypt_data(report_string)
                    # Replace the original report object with the encrypted string
                    data_to_save.assessment_data.narrative_report = encrypted_report_str
                
                # 3. Convert the entire modified Pydantic object to a dictionary.
                # This dictionary is now a valid JSON structure.
                session_data_dict = data_to_save.model_dump()
                session_data_json_string = json.dumps(session_data_dict)

                # 4. Create the new database record using the corrected data types.
                new_history_entry = TestHistory(
                    user_name=username,
                    # Pass the dictionary directly to the JSONB column
                    encrypted_session_data=self.encryption_service.encrypt_data(session_data_json_string),
                    # Pass the separately encrypted report string to the Text column
                    encrypted_final_report=encrypted_report_str
                )
                
                # 5. Add to session and commit
                self.db.add(new_history_entry)
                self.db.commit()
                
                log.info("assessment_history_saved", session_id=final_assessment_result.session_id)
                return True

            except Exception:
                self.db.rollback()
                log.error("assessment_history_save_failed", exc_info=True)
                return False

