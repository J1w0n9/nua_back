import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from nua.db.models import AttemptRow, PlaySessionRow
from nua.domain import InvalidPlayException, PlaySession, get_game_module

_logger = logging.getLogger(__name__)


async def save_play(session: AsyncSession, play: PlaySession) -> bool:
    get_game_module(play.game).validate_play(play)

    existing = await session.get(PlaySessionRow, play.id)

    if existing is not None:
        _ensure_same_device(existing, play)
        return False

    session.add(PlaySessionRow(
        id=play.id,
        device_id=play.device_id,
        game=play.game.value,
        stage_key=play.stage_key,
        started_at=play.started_at,
        ended_at=play.ended_at,
        cleared=play.cleared,
        attempts=[
            AttemptRow(
                seq=seq,
                problem_key=attempt.problem_key,
                attempt_no=attempt.attempt_no,
                correct=attempt.correct,
                detail=attempt.detail
            )
            for seq, attempt in enumerate(play.attempts)
        ]
    ))

    try:
        await session.commit()
    except IntegrityError:
        # A concurrent retry of the same session won the insert.
        await session.rollback()
        _logger.info(f'Play session {play.id} was saved concurrently')
        _ensure_same_device(await session.get(PlaySessionRow, play.id), play)
        return False

    return True


def _ensure_same_device(row: PlaySessionRow | None, play: PlaySession):
    if row is not None and row.device_id != play.device_id:
        raise InvalidPlayException(f'Session {play.id} belongs to another device')
