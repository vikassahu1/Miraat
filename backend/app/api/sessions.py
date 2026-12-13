from datetime import UTC, datetime
from uuid import UUID

from anyio import from_thread
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from app.api.deps import (
    commit,
    current_session,
    existing_session,
    get_crypto,
    get_instruments,
    get_llm_client,
    owned_session,
    start_session,
    verify_csrf,
)
from app.api.helplines import load_helplines
from app.domain.constants import (
    CONSENT_VERSION,
    DELTA,
    MAX_TURNS,
    TAU,
)
from app.domain.models import SessionState, TurnInput, TurnOutput
from app.instruments.registry import Instrument, instrument_for_category
from app.llm.client import LLMClient
from app.llm.fake import PLACEHOLDER_QUESTIONS, FakeEvidenceExtractor
from app.llm.recorder import record_call
from app.persistence import repositories
from app.persistence.crypto import Crypto
from app.persistence.db import get_db
from app.persistence.models import Session
from app.privacy.redaction import redact_pii
from app.safety.gate import CRISIS_MESSAGE, GateResult, Verdict, assess

router = APIRouter(prefix="/api/sessions", tags=["Sessions"], dependencies=[Depends(verify_csrf)])

INSTRUMENT_MESSAGE = "Thank you. I have a few short questions for you next."
OUT_OF_SCOPE_MESSAGE = (
    "Miraat can't screen for what you describe. A doctor or mental health professional can "
    "help, and our helplines page lists people you can call."
)

extractor = FakeEvidenceExtractor()


class TurnView(BaseModel):
    role: str
    content: str


class SessionView(BaseModel):
    id: UUID
    state: SessionState
    turns_used: int
    max_turns: int
    turns: list[TurnView]
    result_id: UUID | None


def _view(db: DbSession, crypto: Crypto, session: Session) -> SessionView:
    result = repositories.get_session_result(db, session.id)
    return SessionView(
        id=session.id,
        state=session.state,
        turns_used=session.turn_count,
        max_turns=MAX_TURNS,
        turns=[
            TurnView(role=turn.role, content=crypto.decrypt(turn.content_enc))
            for turn in repositories.list_turns(db, session.id, session.user_id)
        ],
        result_id=result.id if result else None,
    )


def _leading_category(belief: dict[str, float], *, turns_are_over: bool) -> str | None:
    """Placeholder policy: the category with most keyword hits wins once it clearly leads."""
    ranked = sorted(belief.items(), key=lambda item: item[1], reverse=True)
    if not ranked:
        return None
    total = sum(belief.values())
    top_share = ranked[0][1] / total
    second_share = ranked[1][1] / total if len(ranked) > 1 else 0.0
    if turns_are_over or (top_share >= TAU and top_share - second_share >= DELTA):
        return ranked[0][0]
    return None


def _settle(db: DbSession, session: Session, instruments: dict[str, Instrument], text: str) -> str:
    """Updates the belief from one redacted turn, moves the session on and returns the reply."""
    belief = dict(session.belief)
    for name, hits in extractor.extract(text).items():
        belief[name] = belief.get(name, 0) + hits
    session.belief = belief

    turns_are_over = session.turn_count >= MAX_TURNS
    category = _leading_category(belief, turns_are_over=turns_are_over)
    if category is None and not turns_are_over:
        if session.state == SessionState.INTAKE:
            repositories.move_session(db, session, SessionState.REFINE, "first description")
        return PLACEHOLDER_QUESTIONS[(session.turn_count - 1) % len(PLACEHOLDER_QUESTIONS)]

    session.final_category = category
    if instrument_for_category(instruments, category) is None:
        repositories.move_session(db, session, SessionState.OUT_OF_SCOPE, "no questionnaire")
        return OUT_OF_SCOPE_MESSAGE
    if session.state == SessionState.INTAKE:
        repositories.move_session(db, session, SessionState.REFINE, "first description")
    repositories.move_session(db, session, SessionState.INSTRUMENT, "category settled")
    return INSTRUMENT_MESSAGE


def _check_safety(db: DbSession, session: Session, llm: LLMClient, text: str) -> GateResult:
    safety = from_thread.run(assess, text, llm)
    if check := safety.model_check:
        record_call(
            db,
            session_id=session.id,
            turn_no=session.turn_count,
            stage="safety",
            model=check.model,
            prompt_version=check.prompt_version,
            input_hash=check.input_hash,
            outcome=check.outcome,
        )
    return safety


@router.post("", status_code=status.HTTP_201_CREATED)
def create_session(
    response: Response,
    session: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
) -> SessionView:
    """Starts a fresh session, unless the caller's current one has not been used yet."""
    if session is None or session.state != SessionState.CONSENT:
        session = start_session(db, response, user_id=session.user_id if session else None)
    return _view(db, crypto, session)


@router.get("/current")
def get_current_session(
    session: Session = Depends(current_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
) -> SessionView:
    return _view(db, crypto, session)


@router.post("/{session_id}/consent")
def record_consent(
    session: Session = Depends(owned_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
) -> SessionView:
    if session.state != SessionState.CONSENT:
        raise HTTPException(status.HTTP_409_CONFLICT, "Consent was already recorded")
    session.consent_version = CONSENT_VERSION
    session.consented_at = datetime.now(UTC)
    repositories.move_session(db, session, SessionState.INTAKE, "consent recorded")
    commit(db)
    return _view(db, crypto, session)


@router.post("/{session_id}/turns")
def add_user_turn(
    body: TurnInput,
    session: Session = Depends(owned_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
    instruments: dict[str, Instrument] = Depends(get_instruments),
    llm: LLMClient = Depends(get_llm_client),
) -> TurnOutput:
    if session.state not in (SessionState.INTAKE, SessionState.REFINE):
        raise HTTPException(status.HTTP_409_CONFLICT, "This session is not taking messages")
    text = redact_pii(body.text)
    repositories.add_turn(db, crypto, session.id, "user", text)
    session.turn_count += 1
    safety = _check_safety(db, session, llm, text)
    if safety.verdict is Verdict.CRISIS:
        repositories.move_session(db, session, SessionState.CRISIS, safety.reason)
        reply = CRISIS_MESSAGE
    else:
        reply = _settle(db, session, instruments, text)
    repositories.add_turn(db, crypto, session.id, "assistant", reply)
    commit(db)
    return TurnOutput(
        assistant_message=reply,
        state=session.state,
        turns_used=session.turn_count,
        max_turns=MAX_TURNS,
        resources_banner=safety.verdict is Verdict.UNKNOWN,
        helplines=[] if safety.verdict is Verdict.CLEAR else load_helplines(),
    )
