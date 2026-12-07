from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from nua.domain import Attempt, GameId, ItemKind, MartStep, PlaySession
from nua.domain import reports as domain_reports


class HealthResponse(BaseModel):
    status: str


class ErrorResponse(BaseModel):
    detail: str


class RepairmanDetailIn(BaseModel):
    piece_label: str = Field(min_length=1)
    hold_ms: int = Field(ge=0)
    rotations: int = Field(default=0, ge=0)
    flips: int = Field(default=0, ge=0)


class MartDetailIn(BaseModel):
    step: MartStep
    chosen: str
    expected: str
    slot: int | None = Field(default=None, ge=0)
    answer_word: str | None = None


class BundleIn(BaseModel):
    kind: ItemKind
    count: int = Field(ge=1)


class FruitstoreDetailIn(BaseModel):
    ordered: dict[ItemKind, Annotated[int, Field(ge=0)]]
    delivered_bundles: list[BundleIn]


class DaisoDetailIn(BaseModel):
    item: str = Field(min_length=1)


class AttemptIn(BaseModel):
    problem_key: str = Field(min_length=1, max_length=64)
    attempt_no: int = Field(ge=1)
    correct: bool


class RepairmanAttemptIn(AttemptIn):
    detail: RepairmanDetailIn


class MartAttemptIn(AttemptIn):
    detail: MartDetailIn


class FruitstoreAttemptIn(AttemptIn):
    detail: FruitstoreDetailIn


class DaisoAttemptIn(AttemptIn):
    detail: DaisoDetailIn


class PlayIn(BaseModel):
    session_id: UUID
    stage_key: str = Field(min_length=1, max_length=64)
    started_at: AwareDatetime
    ended_at: AwareDatetime
    cleared: bool


class RepairmanPlayIn(PlayIn):
    game: Literal['repairman']
    attempts: list[RepairmanAttemptIn]


class MartPlayIn(PlayIn):
    game: Literal['mart']
    attempts: list[MartAttemptIn]


class FruitstorePlayIn(PlayIn):
    game: Literal['fruitstore']
    attempts: list[FruitstoreAttemptIn]


class DaisoPlayIn(PlayIn):
    game: Literal['daiso']
    attempts: list[DaisoAttemptIn]


# A plain alias rather than a `type` statement, because FastAPI must see the Annotated body directly.
PlayRequest = Annotated[
    RepairmanPlayIn | MartPlayIn | FruitstorePlayIn | DaisoPlayIn,
    Field(discriminator='game')
]


class PlayCreatedResponse(BaseModel):
    session_id: UUID


def play_to_domain(play: RepairmanPlayIn | MartPlayIn | FruitstorePlayIn | DaisoPlayIn, device_id: UUID) -> PlaySession:
    return PlaySession(
        play.session_id,
        device_id,
        GameId(play.game),
        play.stage_key,
        play.started_at,
        play.ended_at,
        play.cleared,
        [
            Attempt(attempt.problem_key, attempt.attempt_no, attempt.correct, attempt.detail.model_dump(mode='json'))
            for attempt in play.attempts
        ]
    )


class ProgressOut(BaseModel):
    cleared: int
    total: int


class SummaryOut(BaseModel):
    progress: ProgressOut
    total_play_seconds: int
    last_played_at: datetime | None
    first_try_rate: float | None


class LadderStepOut(BaseModel):
    key: str
    title: str
    state: domain_reports.LadderState


class CornerProgressOut(BaseModel):
    corner: str
    title: str
    recovered: int
    total: int


class StageRowOut(BaseModel):
    stage_key: str
    title: str
    result: domain_reports.StageResult
    first_try_rate: float | None
    attempts: int
    duration_seconds: int
    comment: str
    status: domain_reports.Status | None


class ChartPointOut(BaseModel):
    label: str
    value: float
    status: domain_reports.Status | None


class ChartOut(BaseModel):
    key: str
    title: str
    kind: domain_reports.ChartKind
    unit: str
    points: list[ChartPointOut]
    threshold: float | None
    insufficient_data: bool


class HeatmapPieceOut(BaseModel):
    stage_key: str
    piece_key: str
    piece_label: str
    attempts: int
    hold_seconds: float
    rotations: int
    flips: int
    status: domain_reports.Status


class RepairmanStuckOut(BaseModel):
    game: Literal['repairman']
    pieces: list[HeatmapPieceOut]


class MartStripOut(BaseModel):
    corner: str
    word: str
    meaning: domain_reports.Status | None
    sound: domain_reports.Status | None
    assemble: domain_reports.Status | None
    wrong_answer: str | None


class ConfusedPairOut(BaseModel):
    pair: str
    count: int


class MartStuckOut(BaseModel):
    game: Literal['mart']
    strips: list[MartStripOut]
    confused_pairs: list[ConfusedPairOut]


class BundleOut(BaseModel):
    kind: str
    count: int


class FruitstoreOrderOut(BaseModel):
    stage_key: str
    ordered_total: int
    delivered_bundles: list[BundleOut]
    delivered_total: int
    error: int


class ErrorTypeCountOut(BaseModel):
    type: str
    label: str
    count: int


class FruitstoreStuckOut(BaseModel):
    game: Literal['fruitstore']
    orders: list[FruitstoreOrderOut]
    error_types: list[ErrorTypeCountOut]


class PropertyCountOut(BaseModel):
    property: str
    count: int


class WrongItemOut(BaseModel):
    stage_key: str
    item: str
    count: int


class DaisoStuckOut(BaseModel):
    game: Literal['daiso']
    missed_properties: list[PropertyCountOut]
    wrong_items: list[WrongItemOut]


StuckOut = Annotated[
    RepairmanStuckOut | MartStuckOut | FruitstoreStuckOut | DaisoStuckOut,
    Field(discriminator='game')
]


class GameReportResponse(BaseModel):
    game: GameId
    title: str
    generated_at: datetime
    summary: SummaryOut
    ladder: list[LadderStepOut] | None
    corners: list[CornerProgressOut] | None
    stages: list[StageRowOut]
    stuck: StuckOut
    charts: list[ChartOut]
    strengths: list[str]
    cause: str | None
    activities: list[str]


class GameOverviewOut(BaseModel):
    game: GameId
    title: str
    played: bool
    progress: ProgressOut
    last_played_at: datetime | None
    first_try_rate: float | None


class ReportsOverviewResponse(BaseModel):
    games: list[GameOverviewOut]
