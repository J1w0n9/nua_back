from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from nua.domain import Attempt, GameId, PlaySession

DEVICE_ID = UUID('00000000-0000-0000-0000-000000000001')
BASE_TIME = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
GENERATED_AT = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def attempt(problem_key: str, attempt_no: int, correct: bool, **detail: Any) -> Attempt:
    return Attempt(problem_key, attempt_no, correct, detail)


def play(
    game: GameId,
    stage_key: str,
    attempts: list[Attempt],
    cleared: bool = True,
    start_minute: int = 0,
    seconds: int = 60
) -> PlaySession:
    started_at = BASE_TIME + timedelta(minutes=start_minute)

    return PlaySession(
        uuid4(),
        DEVICE_ID,
        game,
        stage_key,
        started_at,
        started_at + timedelta(seconds=seconds),
        cleared,
        attempts
    )
