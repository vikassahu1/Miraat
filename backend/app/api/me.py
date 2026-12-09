from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from app.api.deps import clear_session_cookies, get_crypto, require_user, verify_csrf
from app.persistence import repositories
from app.persistence.crypto import Crypto
from app.persistence.db import get_db
from app.persistence.models import User

router = APIRouter(
    prefix="/api/me",
    tags=["Me"],
    dependencies=[Depends(verify_csrf)],
)


class ResultSummary(BaseModel):
    id: UUID
    instrument_id: str
    instrument_version: str
    score: int
    band: str
    safety_flags: list[str]
    created_at: datetime


@router.get("/results")
def list_results(
    user: User = Depends(require_user), db: DbSession = Depends(get_db)
) -> list[ResultSummary]:
    return [
        ResultSummary.model_validate(result, from_attributes=True)
        for result in repositories.list_results_for_user(db, user.id)
    ]


@router.delete("/results/{result_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_result(
    result_id: UUID, user: User = Depends(require_user), db: DbSession = Depends(get_db)
) -> None:
    if not repositories.delete_result(db, result_id, user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Result not found")
    db.commit()


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    response: Response, user: User = Depends(require_user), db: DbSession = Depends(get_db)
) -> None:
    repositories.delete_user(db, user.id)
    db.commit()
    clear_session_cookies(response)


@router.get("/export")
def export_data(
    user: User = Depends(require_user),
    db: DbSession = Depends(get_db),
    crypto: Crypto = Depends(get_crypto),
) -> dict[str, Any]:
    return {
        "email": user.email,
        "created_at": user.created_at,
        "sessions": [
            {
                "id": session.id,
                "state": session.state,
                "created_at": session.created_at,
                "turns": [
                    {
                        "turn_no": turn.turn_no,
                        "role": turn.role,
                        "content": crypto.decrypt(turn.content_enc),
                    }
                    for turn in repositories.list_turns(db, session.id, user.id)
                ],
            }
            for session in repositories.list_sessions_for_user(db, user.id)
        ],
        "results": [
            {
                **ResultSummary.model_validate(result, from_attributes=True).model_dump(),
                "report": crypto.decrypt(result.report_enc),
            }
            for result in repositories.list_results_for_user(db, user.id)
        ],
    }
