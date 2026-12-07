from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from .plays import GameId

# Thresholds from the Notion spec, to be tuned after user testing.
CHECK_ERROR_RATE = 0.5
CHECK_ATTEMPT_MULTIPLIER = 2
MIN_ATTEMPTS_FOR_CHART = 5
MIN_SESSIONS_FOR_TREND = 3


class Status(StrEnum):
    GOOD = 'good'
    CHECK = 'check'
    STUCK = 'stuck'


class StageResult(StrEnum):
    CLEARED = 'cleared'
    IN_PROGRESS = 'in_progress'
    NOT_STARTED = 'not_started'


class LadderState(StrEnum):
    CLEARED = 'cleared'
    CURRENT = 'current'
    NOT_STARTED = 'not_started'


class ChartKind(StrEnum):
    BAR = 'bar'
    HBAR = 'hbar'
    LINE = 'line'


@dataclass(frozen=True)
class Progress:
    cleared: int
    total: int


@dataclass(frozen=True)
class Summary:
    progress: Progress
    total_play_seconds: int
    last_played_at: datetime | None
    first_try_rate: float | None


@dataclass(frozen=True)
class LadderStep:
    key: str
    title: str
    state: LadderState


@dataclass(frozen=True)
class CornerProgress:
    corner: str
    title: str
    recovered: int
    total: int


@dataclass(frozen=True)
class StageRow:
    stage_key: str
    title: str
    result: StageResult
    first_try_rate: float | None
    attempts: int
    duration_seconds: int
    comment: str
    status: Status | None


@dataclass(frozen=True)
class ChartPoint:
    label: str
    value: float
    status: Status | None = None


@dataclass(frozen=True)
class Chart:
    key: str
    title: str
    kind: ChartKind
    unit: str
    points: list[ChartPoint] = field(default_factory=list)
    threshold: float | None = None
    insufficient_data: bool = False


@dataclass(frozen=True)
class HeatmapPiece:
    stage_key: str
    piece_key: str
    piece_label: str
    attempts: int
    hold_seconds: float
    rotations: int
    flips: int
    status: Status


@dataclass(frozen=True)
class RepairmanStuck:
    pieces: list[HeatmapPiece] = field(default_factory=list)
    game: str = GameId.REPAIRMAN.value


@dataclass(frozen=True)
class MartStrip:
    corner: str
    word: str
    meaning: Status | None
    sound: Status | None
    assemble: Status | None
    wrong_answer: str | None


@dataclass(frozen=True)
class ConfusedPair:
    pair: str
    count: int


@dataclass(frozen=True)
class MartStuck:
    strips: list[MartStrip] = field(default_factory=list)
    confused_pairs: list[ConfusedPair] = field(default_factory=list)
    game: str = GameId.MART.value


@dataclass(frozen=True)
class Bundle:
    kind: str
    count: int


@dataclass(frozen=True)
class FruitstoreOrder:
    stage_key: str
    ordered_total: int
    delivered_bundles: list[Bundle]
    delivered_total: int
    error: int


@dataclass(frozen=True)
class ErrorTypeCount:
    type: str
    label: str
    count: int


@dataclass(frozen=True)
class FruitstoreStuck:
    orders: list[FruitstoreOrder] = field(default_factory=list)
    error_types: list[ErrorTypeCount] = field(default_factory=list)
    game: str = GameId.FRUITSTORE.value


@dataclass(frozen=True)
class PropertyCount:
    property: str
    count: int


@dataclass(frozen=True)
class WrongItem:
    stage_key: str
    item: str
    count: int


@dataclass(frozen=True)
class DaisoStuck:
    missed_properties: list[PropertyCount] = field(default_factory=list)
    wrong_items: list[WrongItem] = field(default_factory=list)
    game: str = GameId.DAISO.value


type StuckData = RepairmanStuck | MartStuck | FruitstoreStuck | DaisoStuck


@dataclass(frozen=True)
class GameReport:
    game: GameId
    title: str
    generated_at: datetime
    summary: Summary
    ladder: list[LadderStep] | None
    corners: list[CornerProgress] | None
    stages: list[StageRow]
    stuck: StuckData
    charts: list[Chart]
    strengths: list[str]
    cause: str | None
    activities: list[str]


@dataclass(frozen=True)
class GameOverview:
    game: GameId
    title: str
    played: bool
    progress: Progress
    last_played_at: datetime | None
    first_try_rate: float | None
