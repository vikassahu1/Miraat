from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session as DbSession

from app.api.deps import existing_session, get_crypto, get_instruments, verify_csrf
from app.api.helplines import load_helplines
from app.domain.models import ResultView
from app.instruments.registry import Instrument
from app.persistence import repositories
from app.persistence.crypto import Crypto
from app.persistence.db import get_db
from app.persistence.models import Result, Session
from app.services.pdf_report_service import generate_pdf_from_report

router = APIRouter(prefix="/api/results", tags=["Results"], dependencies=[Depends(verify_csrf)])

NEXT_STEPS = (
    "A screening score is a starting point, not a diagnosis. Consider sharing this result with a "
    "doctor or mental health professional, especially if your symptoms affect your daily life. "
    "If you feel unsafe, contact a helpline right away."
)
DISCLAIMER = (
    "Miraat is a screening tool. It does not diagnose any condition and does not replace "
    "professional care."
)


def result_view(result: Result, instrument: Instrument, crypto: Crypto) -> ResultView:
    return ResultView(
        id=result.id,
        instrument_id=instrument.id,
        instrument_name=instrument.name,
        score=result.score,
        max_score=instrument.max_score,
        band=result.band,
        summary=crypto.decrypt(result.report_enc),
        safety_flags=result.safety_flags,
        helplines=load_helplines() if result.safety_flags else [],
        next_steps=NEXT_STEPS,
        disclaimer=DISCLAIMER,
        created_at=result.created_at,
    )


def _owned_result(result_id: UUID, caller: Session | None, db: DbSession) -> Result:
    result = (
        repositories.get_result_for_caller(db, result_id, caller.id, caller.user_id)
        if caller
        else None
    )
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Result not found")
    return result


@router.get("/{result_id}")
def get_result(
    result_id: UUID,
    caller: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
    instruments: dict[str, Instrument] = Depends(get_instruments),
) -> ResultView:
    result = _owned_result(result_id, caller, db)
    return result_view(result, instruments[result.instrument_id], crypto)


@router.get("/{result_id}/pdf", response_class=Response)
def get_result_pdf(
    result_id: UUID,
    caller: Session | None = Depends(existing_session),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
    instruments: dict[str, Instrument] = Depends(get_instruments),
) -> Response:
    result = _owned_result(result_id, caller, db)
    pdf = generate_pdf_from_report(result_view(result, instruments[result.instrument_id], crypto))
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="miraat-report.pdf"'},
    )
