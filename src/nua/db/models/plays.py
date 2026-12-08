from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base


class PlaySessionRow(Base):
    __tablename__ = 'play_sessions'
    __table_args__ = (Index('ix_play_sessions_device_game_started', 'device_id', 'game', 'started_at'),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    device_id: Mapped[UUID] = mapped_column(Uuid)
    game: Mapped[str] = mapped_column(String(32))
    stage_key: Mapped[str] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cleared: Mapped[bool]

    attempts: Mapped[list['AttemptRow']] = relationship(
        back_populates='session',
        cascade='all, delete-orphan',
        order_by='AttemptRow.seq',
        lazy='selectin'
    )


class AttemptRow(Base):
    __tablename__ = 'attempts'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[UUID] = mapped_column(ForeignKey('play_sessions.id', ondelete='CASCADE'), index=True)
    seq: Mapped[int]
    problem_key: Mapped[str] = mapped_column(String(64))
    attempt_no: Mapped[int]
    correct: Mapped[bool]
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB)

    session: Mapped[PlaySessionRow] = relationship(back_populates='attempts')
