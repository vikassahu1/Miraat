from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from app.api.deps import commit, get_crypto, get_instruments, owned_session, verify_csrf
from app.api.results import result_view
from app.domain.models import ItemView, OptionView, QuestionnaireView, ResultView, SessionState
from app.instruments.registry import Instrument, instrument_for_category
from app.instruments.scoring import InvalidAnswers, score
from app.persistence import repositories
from app.persistence.crypto import Crypto
from app.persistence.db import get_db
from app.persistence.models import Session

router = APIRouter(
    prefix="/api/sessions/{session_id}/questionnaire",
    tags=["Questionnaire"],
    dependencies=[Depends(verify_csrf)],
)


class AnswerRequest(BaseModel):
    value: int


def _instrument_in_progress(session: Session, instruments: dict[str, Instrument]) -> Instrument:
    instrument = instrument_for_category(instruments, session.final_category)
    if session.state != SessionState.INSTRUMENT or instrument is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This session has no open questionnaire")
    return instrument


@router.get("")
def get_questionnaire(
    session: Session = Depends(owned_session),
    db: DbSession = Depends(get_db),
    instruments: dict[str, Instrument] = Depends(get_instruments),
) -> QuestionnaireView:
    instrument = _instrument_in_progress(session, instruments)
    answers = repositories.get_answers(db, session.id, instrument.id)
    return QuestionnaireView(
        instrument_id=instrument.id,
        version=instrument.version,
        name=instrument.name,
        stem=instrument.stem,
        items=[
            ItemView(
                id=item.id,
                text=item.text,
                options=[OptionView(label=o.label, score=o.score) for o in item.options],
                answer=answers.get(item.id),
            )
            for item in instrument.items
        ],
    )


@router.put("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def save_answer(
    item_id: str,
    body: AnswerRequest,
    session: Session = Depends(owned_session),
    db: DbSession = Depends(get_db),
    instruments: dict[str, Instrument] = Depends(get_instruments),
) -> Response:
    instrument = _instrument_in_progress(session, instruments)
    item = next((item for item in instrument.items if item.id == item_id), None)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")
    if body.value not in item.scores:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Answer is not one of the options"
        )
    repositories.save_answer(db, session.id, instrument, item.id, body.value)
    commit(db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/submit")
def submit_questionnaire(
    session: Session = Depends(owned_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
    instruments: dict[str, Instrument] = Depends(get_instruments),
) -> ResultView:
    instrument = _instrument_in_progress(session, instruments)
    answers = repositories.get_answers(db, session.id, instrument.id)
    try:
        scored = score(instrument, answers)
    except InvalidAnswers as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(error)) from None
    result = repositories.create_result(db, crypto, session, instrument, scored)
    repositories.move_session(db, session, SessionState.REPORT, "questionnaire scored")
    commit(db)
    return result_view(result, instrument, crypto)
