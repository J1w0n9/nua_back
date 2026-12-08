from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from .exceptions import DomainException


class GameNotFoundException(DomainException): ...


class InvalidPlayException(DomainException): ...


class GameId(StrEnum):
    REPAIRMAN = 'repairman'
    MART = 'mart'
    FRUITSTORE = 'fruitstore'
    DAISO = 'daiso'


@dataclass(frozen=True)
class Attempt:
    problem_key: str
    attempt_no: int
    correct: bool
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlaySession:
    id: UUID
    device_id: UUID
    game: GameId
    stage_key: str
    started_at: datetime
    ended_at: datetime
    cleared: bool
    attempts: list[Attempt] = field(default_factory=list)

    @property
    def duration_seconds(self) -> float:
        return (self.ended_at - self.started_at).total_seconds()


@dataclass(frozen=True)
class StageDefinition:
    key: str
    title: str
    level: str
    order: int


@dataclass(frozen=True)
class LevelDefinition:
    key: str
    title: str
