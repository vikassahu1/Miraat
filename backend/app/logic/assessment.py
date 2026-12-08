from fastapi import HTTPException
from app.services.schemas import SessionData, AssessmentSubmitRequest
from app.services.assessment_service import AssessmentService


def submit_assessment(
    request: AssessmentSubmitRequest,
    assessment_service: AssessmentService
) -> SessionData:
    """
    Receives the full set of answers, scores them, and returns the
    final, completed SessionData object containing the full report.
    """
    session_data = request.session_data
    answers = request.answers

    if session_data.status != "assessing":
        raise HTTPException(status_code=400, detail="Session is not in the assessing state.")

    # This single function call does all the work..append ans in summary of AssementReport schema 
    completed_session_data = assessment_service.score_and_conclude_assessment(
        session_data, answers
    )
    
    return completed_session_data