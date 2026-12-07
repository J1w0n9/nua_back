from collections import defaultdict
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nua.db.models import PlaySessionRow
from nua.domain import GAME_MODULES, Attempt, GameId, GameOverview, GameReport, PlaySession, get_game_module


async def get_game_report(session: AsyncSession, device_id: UUID, game: str, generated_at: datetime) -> GameReport:
    module = get_game_module(game)
    sessions = await _load_sessions(session, device_id, module.game)

    return module.build_report(sessions, generated_at)


async def get_overview(session: AsyncSession, device_id: UUID) -> list[GameOverview]:
    sessions = await _load_sessions(session, device_id, None)
    by_game: dict[GameId, list[PlaySession]] = defaultdict(list)

    for play in sessions:
        by_game[play.game].append(play)

    return [module.build_overview(by_game.get(module.game, [])) for module in GAME_MODULES]


async def _load_sessions(session: AsyncSession, device_id: UUID, game: GameId | None) -> list[PlaySession]:
    statement = select(PlaySessionRow).where(PlaySessionRow.device_id == device_id)

    if game is not None:
        statement = statement.where(PlaySessionRow.game == game.value)

    rows = await session.scalars(statement.order_by(PlaySessionRow.started_at))

    return [_to_domain(row) for row in rows]


def _to_domain(row: PlaySessionRow) -> PlaySession:
    return PlaySession(
        row.id,
        row.device_id,
        GameId(row.game),
        row.stage_key,
        row.started_at,
        row.ended_at,
        row.cleared,
        [Attempt(attempt.problem_key, attempt.attempt_no, attempt.correct, attempt.detail) for attempt in row.attempts]
    )
