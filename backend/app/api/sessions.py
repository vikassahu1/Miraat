import re
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from anyio import from_thread
from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession
from sqlalchemy.orm.exc import StaleDataError

from app.api import events
from app.api.deps import (
    SESSION_CHANGED,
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
from app.domain import belief
from app.domain.constants import (
    CONSENT_VERSION,
    MAX_TURNS,
    QUESTION_CONTEXT_TURNS,
    TURN_BUDGET_S,
)
from app.domain.evidence import extract, extract_by_keywords
from app.domain.models import Category, SessionState, TurnInput, TurnOutput
from app.domain.policy import (
    Continue,
    Decision,
    OfferTop2,
    OutOfScope,
    ProbeTarget,
    Screen,
    decide,
    top_two,
)
from app.domain.question import fallback_question, write_question
from app.instruments.registry import Instrument
from app.llm.budget import DeadlineClient, is_over_budget
from app.llm.client import LLMClient
from app.llm.recorder import record_model_call
from app.llm.schemas import TurnEvidence
from app.observability import tracing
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
CHOICE_MESSAGE = (
    "I could screen for either of two things. Which feels closer to what you are going through: "
    "{first} or {second}?"
)
CHOICE_LABELS = {
    Category.DEPRESSION: "low mood",
    Category.ANXIETY: "worry and anxiety",
    Category.TRAUMA: "the effects of a distressing event",
    Category.ALCOHOL: "alcohol use",
    Category.DRUG_USE: "drug use",
}
PLACEHOLDER = re.compile(r"\[(?:CREDITCARD|EMAIL|PHONE|PERSON|GPE|ORG|LOC)\]")


class TurnView(BaseModel):
    role: str
    content: str


class SessionView(BaseModel):
    id: UUID
    state: SessionState
    turns_used: int
    max_turns: int
    turns: list[TurnView]
    choices: list[Category]
    result_id: UUID | None


def _covered(instruments: dict[str, Instrument]) -> set[str]:
    return {instrument.category for instrument in instruments.values()}


def _awaiting_choice(session: Session) -> bool:
    """Refining only goes past the turn limit while two screenings are on offer."""
    return session.state == SessionState.REFINE and session.turn_count >= MAX_TURNS


def _choices(session: Session, instruments: dict[str, Instrument]) -> list[Category]:
    if not _awaiting_choice(session):
        return []
    return list(top_two(belief.probabilities(session.belief), _covered(instruments)))


def _choice_message(pair: list[Category]) -> str:
    first, second = (CHOICE_LABELS[category] for category in pair)
    return CHOICE_MESSAGE.format(first=first, second=second)


def _view(
    db: DbSession, crypto: Crypto, instruments: dict[str, Instrument], session: Session
) -> SessionView:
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
        choices=_choices(session, instruments),
        result_id=result.id if result else None,
    )


def _start_refining(db: DbSession, session: Session) -> None:
    if session.state == SessionState.INTAKE:
        repositories.move_session(db, session, SessionState.REFINE, "first description")


def _start_screening(db: DbSession, session: Session, category: Category, reason: str) -> str:
    session.final_category = category.value
    _start_refining(db, session)
    repositories.move_session(db, session, SessionState.INSTRUMENT, reason)
    return INSTRUMENT_MESSAGE


def _ask(
    db: DbSession, crypto: Crypto, session: Session, llm: LLMClient | None, target: ProbeTarget
) -> str:
    if llm is None:
        return fallback_question(target)
    events.publish(session.id, "writing")
    recent = repositories.list_turns(db, session.id, session.user_id)[-QUESTION_CONTEXT_TURNS:]
    turns = [(turn.role, crypto.decrypt(turn.content_enc)) for turn in recent]
    with tracing.span("question", metadata={"probe_dimension": target.dimension}) as span:
        question = from_thread.run(write_question, target, turns, llm)
        span.update(metadata={"passed_checks": not question.fallback_used})
    record_model_call(db, session, "question", question.call, fallback_used=question.fallback_used)
    return question.text


def _top_three(logodds: dict[str, float]) -> dict[str, float]:
    ranked = sorted(belief.probabilities(logodds).items(), key=lambda item: -item[1])
    return {category: round(probability, 3) for category, probability in ranked[:3]}


def _update_belief(session: Session, evidence: TurnEvidence) -> None:
    with tracing.span("belief.update") as span:
        before = _top_three(session.belief)
        session.belief = belief.update(session.belief, evidence)
        after = _top_three(session.belief)
        delta = {
            category: round(probability - before.get(category, 0.0), 3)
            for category, probability in after.items()
        }
        span.update(metadata={"top3_before": before, "top3_after": after, "delta": delta})


def _decide(session: Session, instruments: dict[str, Instrument]) -> Decision:
    with tracing.span("policy") as span:
        decision = decide(
            session.state,
            belief.probabilities(session.belief),
            session.turn_count,
            session.off_topic_count,
            _covered(instruments),
        )
        span.update(metadata={"decision": type(decision).__name__, **asdict(decision)})
    return decision


def _settle(
    db: DbSession,
    crypto: Crypto,
    session: Session,
    instruments: dict[str, Instrument],
    llm: LLMClient | None,
    text: str,
) -> str:
    """Updates the belief from one redacted turn, moves the session on and returns the reply.

    Without a model the reply comes from keywords and templates.
    """
    events.publish(session.id, "understanding")
    extraction = from_thread.run(extract, text, llm) if llm else extract_by_keywords(text)
    for attempt, call in enumerate(extraction.calls):
        is_last = attempt == len(extraction.calls) - 1
        record_model_call(
            db,
            session,
            "extraction",
            call,
            retries=attempt,
            fallback_used=extraction.fallback_used and is_last,
        )

    session.off_topic_count += extraction.evidence.off_topic
    _update_belief(session, extraction.evidence)
    match _decide(session, instruments):
        case Screen(category):
            return _start_screening(db, session, category, "category settled")
        case OutOfScope(reason):
            repositories.move_session(db, session, SessionState.OUT_OF_SCOPE, reason)
            return OUT_OF_SCOPE_MESSAGE
        case OfferTop2(categories):
            _start_refining(db, session)
            return _choice_message(list(categories))
        case Continue(probe_target):
            _start_refining(db, session)
            return _ask(db, crypto, session, llm, probe_target)


def _check_safety(db: DbSession, session: Session, llm: LLMClient, text: str) -> GateResult:
    safety = from_thread.run(assess, text, llm)
    if safety.model_check:
        record_model_call(db, session, "safety", safety.model_check)
    return safety


def _take_message(
    db: DbSession,
    crypto: Crypto,
    session: Session,
    instruments: dict[str, Instrument],
    llm: LLMClient,
    message: str,
    degraded: bool,
) -> tuple[str, Verdict]:
    with tracing.span("redact") as span:
        text = redact_pii(message)
        redacted = len(PLACEHOLDER.findall(text)) - len(PLACEHOLDER.findall(message))
        span.update(output=text, metadata={"entities_redacted_count": max(redacted, 0)})
    repositories.add_turn(db, crypto, session.id, "user", text)
    awaiting_choice = _awaiting_choice(session)
    if not awaiting_choice:
        session.turn_count += 1
    events.publish(session.id, "safety")
    safety = _check_safety(db, session, llm, text)
    if safety.verdict is Verdict.CRISIS:
        repositories.move_session(db, session, SessionState.CRISIS, safety.reason)
        reply = CRISIS_MESSAGE
    elif awaiting_choice:
        # The turn limit is used up, so the message is only checked for risk.
        reply = _choice_message(_choices(session, instruments))
    else:
        reply = _settle(db, crypto, session, instruments, None if degraded else llm, text)
    return reply, safety.verdict


def _take_choice(
    db: DbSession, session: Session, instruments: dict[str, Instrument], choice: Category
) -> str:
    if not _awaiting_choice(session):
        raise HTTPException(status.HTTP_409_CONFLICT, "There is no choice to make")
    if choice not in _choices(session, instruments):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "That was not one of the options")
    return _start_screening(db, session, choice, "user choice")


@router.post("", status_code=status.HTTP_201_CREATED)
def create_session(
    response: Response,
    session: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
    instruments: dict[str, Instrument] = Depends(get_instruments),
) -> SessionView:
    """Starts a fresh session, unless the caller's current one has not been used yet."""
    if session is None or session.state != SessionState.CONSENT:
        session = start_session(db, response, user_id=session.user_id if session else None)
    return _view(db, crypto, instruments, session)


@router.get("/current")
def get_current_session(
    session: Session = Depends(current_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
    instruments: dict[str, Instrument] = Depends(get_instruments),
) -> SessionView:
    return _view(db, crypto, instruments, session)


@router.post("/{session_id}/consent")
def record_consent(
    session: Session = Depends(owned_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
    instruments: dict[str, Instrument] = Depends(get_instruments),
) -> SessionView:
    if session.state != SessionState.CONSENT:
        raise HTTPException(status.HTTP_409_CONFLICT, "Consent was already recorded")
    session.consent_version = CONSENT_VERSION
    session.consented_at = datetime.now(UTC)
    repositories.move_session(db, session, SessionState.INTAKE, "consent recorded")
    commit(db)
    return _view(db, crypto, instruments, session)


def _run_turn(
    db: DbSession,
    crypto: Crypto,
    session: Session,
    instruments: dict[str, Instrument],
    llm: LLMClient,
    body: TurnInput,
) -> TurnOutput:
    if session.state not in (SessionState.INTAKE, SessionState.REFINE):
        raise HTTPException(status.HTTP_409_CONFLICT, "This session is not taking messages")
    degraded = is_over_budget(db, session.id, datetime.now(UTC))
    if body.text is not None:
        # The safety check still asks the model when the budget is spent.
        llm = DeadlineClient(llm, TURN_BUDGET_S)
        reply, verdict = _take_message(db, crypto, session, instruments, llm, body.text, degraded)
    else:
        assert body.choice is not None
        reply, verdict = _take_choice(db, session, instruments, body.choice), Verdict.CLEAR
    repositories.add_turn(db, crypto, session.id, "assistant", reply)
    return TurnOutput(
        assistant_message=reply,
        state=session.state,
        turns_used=session.turn_count,
        max_turns=MAX_TURNS,
        resources_banner=verdict is Verdict.UNKNOWN,
        helplines=[] if verdict is Verdict.CLEAR else load_helplines(),
        choices=_choices(session, instruments),
        degraded=degraded,
    )


def _stored_reply(db: DbSession, crypto: Crypto, session_id: UUID, key: UUID) -> TurnOutput | None:
    stored = repositories.get_turn_response(db, session_id, key)
    return TurnOutput.model_validate_json(crypto.decrypt(stored)) if stored else None


@router.post("/{session_id}/turns")
def add_user_turn(
    body: TurnInput,
    idempotency_key: Annotated[UUID, Header()],
    session: Session = Depends(owned_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
    instruments: dict[str, Instrument] = Depends(get_instruments),
    llm: LLMClient = Depends(get_llm_client),
) -> TurnOutput:
    """Sending a key again returns the first reply and changes nothing."""
    session_id = session.id
    with events.reporting_outcome(session_id):
        if stored := _stored_reply(db, crypto, session_id, idempotency_key):
            return stored
        try:
            with tracing.turn(
                session_id,
                session.user_id,
                turn_no=session.turn_count + 1,
                state_before=session.state,
            ) as trace:
                output = _run_turn(db, crypto, session, instruments, llm, body)
                repositories.save_turn_response(
                    db, session_id, idempotency_key, crypto.encrypt(output.model_dump_json())
                )
                db.commit()
                trace.update(
                    output=output.assistant_message,
                    metadata={"state_after": output.state, "degraded": output.degraded},
                )
        except (IntegrityError, StaleDataError):
            db.rollback()
            # The same request may have been saved while this one was running.
            if stored := _stored_reply(db, crypto, session_id, idempotency_key):
                return stored
            raise HTTPException(status.HTTP_409_CONFLICT, SESSION_CHANGED) from None
        return output
