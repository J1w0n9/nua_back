from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from nua.domain import Attempt, GameId, ItemKind, MartStep, PlaySession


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
