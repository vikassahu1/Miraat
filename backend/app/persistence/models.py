from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.models import SessionState
from app.persistence.db import Base

# The variants let the tests build the same tables in SQLite.
JsonColumn = JSON().with_variant(JSONB(), "postgresql")
BigIntegerKey = BigInteger().with_variant(Integer(), "sqlite")


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _session_id(*, index: bool = True) -> Mapped[UUID]:
    return mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=index)


def _owner_id() -> Mapped[UUID | None]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = _owner_id()
    state: Mapped[SessionState] = mapped_column(
        Enum(SessionState, name="session_state", values_callable=lambda e: [s.value for s in e]),
        default=SessionState.CONSENT,
    )
    version: Mapped[int] = mapped_column(Integer)
    consent_version: Mapped[str | None] = mapped_column(String(32))
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    belief: Mapped[dict[str, float]] = mapped_column(JsonColumn, default=dict)
    final_category: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    __mapper_args__ = {"version_id_col": version}


class Turn(Base):
    __tablename__ = "turns"
    __table_args__ = (UniqueConstraint("session_id", "turn_no"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = _session_id(index=False)
    turn_no: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(16))
    content_enc: Mapped[str] = mapped_column(Text)
    key_id: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = _created_at()


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(BigIntegerKey, Identity(), primary_key=True)
    session_id: Mapped[UUID] = _session_id()
    turn_no: Mapped[int] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(64))
    prompt_version: Mapped[str | None] = mapped_column(String(64))
    input_hash: Mapped[str | None] = mapped_column(String(64))
    output_json: Mapped[dict[str, Any] | None] = mapped_column(JsonColumn)
    valid: Mapped[bool]
    retries: Mapped[int] = mapped_column(Integer, default=0)
    fallback_used: Mapped[bool] = mapped_column(default=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    tokens_in: Mapped[int | None] = mapped_column(Integer)
    tokens_out: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    created_at: Mapped[datetime] = _created_at()


class QuestionnaireResponse(Base):
    __tablename__ = "questionnaire_responses"
    __table_args__ = (UniqueConstraint("session_id", "instrument_id", "item_id"),)

    id: Mapped[int] = mapped_column(BigIntegerKey, Identity(), primary_key=True)
    session_id: Mapped[UUID] = _session_id(index=False)
    instrument_id: Mapped[str] = mapped_column(String(32))
    instrument_version: Mapped[str] = mapped_column(String(32))
    item_id: Mapped[str] = mapped_column(String(32))
    value: Mapped[int] = mapped_column(Integer)
    answered_at: Mapped[datetime] = _created_at()


class Result(Base):
    __tablename__ = "results"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = _session_id()
    user_id: Mapped[UUID | None] = _owner_id()
    instrument_id: Mapped[str] = mapped_column(String(32))
    instrument_version: Mapped[str] = mapped_column(String(32))
    score: Mapped[int] = mapped_column(Integer)
    band: Mapped[str] = mapped_column(String(64))
    safety_flags: Mapped[list[str]] = mapped_column(JsonColumn, default=list)
    report_enc: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()


class V2User(Base):
    __tablename__ = "user_info"
    name = Column(String, primary_key=True)
    age = Column(Integer, nullable=True)
    gender = Column(String, nullable=True)
    email = Column(String, unique=True)
    hashed_password = Column(String)


class TestHistory(Base):
    __tablename__ = "test_history"
    test_id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(DateTime, default=datetime.now, nullable=False)
    user_name = Column(String(50), nullable=False)
    encrypted_session_data = Column(Text, nullable=False)
    encrypted_final_report = Column(Text, nullable=False)
