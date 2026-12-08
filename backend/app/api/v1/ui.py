# app/api/v1/ui.py
import json
import uuid

import structlog
from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from typing import Optional, Dict, Any

# Import your schemas and ALL your services
from app.services.schemas import SessionData, ConversationTurn, StartRequest, RespondRequest, AssessmentSubmitRequest
from app.services.conversation_service import ConversationService
from app.services.triage_service import TriageService
from app.services.assessment_service import AssessmentService
from app.services.report_service import FinalReportService
from app.privacy.redaction import redact_pii

from app.logic.conversation import start_conversation as start_conversation_logic, respond_conversation as respond_conversation_logic
from app.logic.assessment import submit_assessment as submit_assessment_logic

log = structlog.get_logger()


def _internal_error_message(event: str) -> str:
    """Logs the active exception and returns a message that is safe to show."""
    error_id = uuid.uuid4().hex
    log.error(event, error_id=error_id, exc_info=True)
    return f"Something went wrong. Please try again. Reference: {error_id}"


# --- Dependency Injection Setup ---
def get_convo_service() -> ConversationService: 
    # This will be overridden by main.py
    raise NotImplementedError("Service dependency not properly injected")

def get_triage_service() -> TriageService: 
    # This will be overridden by main.py
    raise NotImplementedError("Service dependency not properly injected")

def get_assessment_service() -> AssessmentService: 
    # This will be overridden by main.py
    raise NotImplementedError("Service dependency not properly injected")

def get_report_service() -> FinalReportService: 
    # This will be overridden by main.py
    raise NotImplementedError("Service dependency not properly injected")

router = APIRouter()
templates = Jinja2Templates(directory="templates")

# --- Endpoint 1: Renders the initial chat box ---
@router.get("/initial_chat_view", response_class=HTMLResponse)
async def get_initial_chat_view(request: Request):
    """This renders the chat_view when the session_data is None"""
    return templates.TemplateResponse("partials/init_chat_interface.html", {
        "request": request,
        "session_data": None  # This triggers the initial form rendering
    })

# --- Endpoint 2: The main conversation endpoint ---
@router.post("/conversation_turn", response_class=HTMLResponse)
async def handle_conversation_turn(
    request: Request,
    user_input: str = Form(...),
    session_data_json: Optional[str] = Form(None),
    convo_service: ConversationService = Depends(get_convo_service),
    triage_service: TriageService = Depends(get_triage_service),
    assessment_service: AssessmentService = Depends(get_assessment_service)
):
    """
    This single endpoint handles BOTH starting a conversation AND continuing it.
    """
    try:
        # --- PII Redaction ---
        pii_input = redact_pii(user_input)

        user_input = pii_input if pii_input else user_input  # Fallback to original if redaction fails

        if session_data_json is None:
            # --- THIS IS THE FIRST TURN ---
            # Consent is handled on frontend via localStorage, so we assume true here
            start_request = StartRequest(initial_text=user_input, consent_given=True)
            start_response = start_conversation_logic(start_request, convo_service)
            updated_state = start_response.session_data
            
        else:
            # --- THIS IS A SUBSEQUENT TURN ---
            current_state = SessionData(**json.loads(session_data_json))
            respond_request = RespondRequest(user_answer=user_input, session_data=current_state)
            respond_result = respond_conversation_logic(respond_request, convo_service, triage_service)
            
            # Handle RespondResponse object
            if respond_result.status == "assessment_ready":
                # Time to show assessment form
                session_data = respond_result.session_data
                
                try:
                    instrument = assessment_service.get_instrument_for_category(session_data.final_category)
                    if instrument is None:
                        return templates.TemplateResponse("partials/no_questionnaire.html", {
                            "request": request,
                            "crisis": session_data.final_category == "Suicidal_Tendencies"
                        })

                    # Create assessment form HTML - return directly for HTMX target replacement
                    return templates.TemplateResponse("partials/assessment_workspace.html", {
                        "request": request,
                        "session_data": session_data.model_dump(),
                        "instrument": instrument
                    })

                except Exception:
                    message = _internal_error_message("assessment_load_failed")
                    error_html = f'<div class="p-4 text-red-600">{message}</div>'
                    return HTMLResponse(error_html)
            
            else:
                # Continue conversation normally
                updated_state = respond_result.session_data
                
        # Render regular chat interface for ongoing conversation
        return templates.TemplateResponse("partials/chat_interface.html", {
            "request": request,
            "session_data": updated_state.model_dump()
        })
        
    except HTTPException as e:
        # Raised on purpose by the conversation logic, including the high-risk message.
        error_message = e.detail
    except Exception:
        error_message = _internal_error_message("conversation_turn_failed")

    return templates.TemplateResponse("partials/chat_interface.html", {
        "request": request,
        "session_data": None,
        "error_message": error_message
    })


# --- Endpoint 4: Assessment form submission ---
@router.post("/submit_assessment", response_class=HTMLResponse)
async def submit_assessment_endpoint(
    request: Request,
    session_data_json: str = Form(...),
    username: str = Form(...),
    assessment_service: AssessmentService = Depends(get_assessment_service),
    report_service: FinalReportService = Depends(get_report_service)
):
    """
    Handles submission of assessment answers and generates final report
    """

    
    try:
        # Parse session data
        session_data = SessionData(**json.loads(session_data_json))
        
        # Collect all answers from the form
        form_data = await request.form()
        assessment_answers = {}
        
        for key, value in form_data.items():
            if key.startswith('answer_'):
                question_id = key.replace('answer_', '')
                assessment_answers[question_id] = value
        
        # !IMPORTANT: format if assessment answers need is Dict[string[question_id]:int[answer_index]]
        
        # Create assessment request
        assessment_request = AssessmentSubmitRequest(
            session_data=session_data,
            answers=assessment_answers
        )
        
        # Process assessment
        assessment_result = submit_assessment_logic(
            assessment_request, 
            assessment_service, 
        )
        

        # Save data to DB
        try:
            history_saving_flag = assessment_service.save_assessment_history(
                username=username,
                final_assessment_result=assessment_result 
            )
        except Exception:
            log.error("assessment_history_save_failed", exc_info=True)
            history_saving_flag = False
        
        # Return results view directly for HTMX target replacement
        return templates.TemplateResponse("partials/results_workspace.html", {
            "request": request,
            "session_data": assessment_result.model_dump(),
            "final_report": assessment_result.assessment_data.narrative_report.model_dump() if assessment_result.assessment_data and assessment_result.assessment_data.narrative_report else None,
            "history_saving_flag": history_saving_flag
        })
        
    except Exception:
        message = _internal_error_message("assessment_submit_failed")
        error_html = f'<div class="p-4 text-red-600">{message}</div>'
        return HTMLResponse(error_html)


# --- Endpoint 5: Load main assessment interface ---
@router.get("/", response_class=HTMLResponse)
async def get_assessment_interface(request: Request):
    """Main endpoint to load the assessment interface"""
    return templates.TemplateResponse("assess.html", {
        "request": request
    })
