from datetime import timedelta

import pytest

from nua.domain import GameId, GameNotFoundException, InvalidPlayException, games, reports

from factories import GENERATED_AT, attempt, play


def test_get_game_module_finds_registered_game():
    assert games.get_game_module('repairman').game is GameId.REPAIRMAN


def test_get_game_module_rejects_unknown_game():
    with pytest.raises(GameNotFoundException):
        games.get_game_module('chess')


def test_validate_play_rejects_unknown_stage():
    with pytest.raises(InvalidPlayException):
        games.get_game_module('repairman').validate_play(play(GameId.REPAIRMAN, '99', []))


def test_validate_play_rejects_reversed_time():
    session = play(GameId.REPAIRMAN, '1', [])
    reversed_session = type(session)(
        session.id,
        session.device_id,
        session.game,
        session.stage_key,
        session.ended_at,
        session.started_at - timedelta(seconds=1),
        session.cleared,
        session.attempts
    )

    with pytest.raises(InvalidPlayException):
        games.get_game_module('repairman').validate_play(reversed_session)


def test_validate_play_rejects_duplicate_attempt_number():
    session = play(GameId.REPAIRMAN, '1', [attempt('a', 1, False), attempt('a', 1, True)])

    with pytest.raises(InvalidPlayException):
        games.get_game_module('repairman').validate_play(session)


def test_report_without_records_is_empty_but_complete():
    module = games.get_game_module('repairman')

    report = module.build_report([], GENERATED_AT)

    assert report.summary.progress == reports.Progress(0, 17)
    assert report.summary.last_played_at is None
    assert all(row.result is reports.StageResult.NOT_STARTED for row in report.stages)
    assert report.ladder[0].state is reports.LadderState.CURRENT
    assert report.stuck == reports.RepairmanStuck()
    assert report.charts == []
    assert report.strengths == []
    assert report.cause is None
    assert report.activities == []


def test_report_ignores_sessions_of_unknown_stages():
    module = games.get_game_module('repairman')

    report = module.build_report([play(GameId.REPAIRMAN, 'ghost', [attempt('a', 1, True)])], GENERATED_AT)

    assert report.summary.progress.cleared == 0


def test_overview_reports_played_flag():
    module = games.get_game_module('repairman')

    assert module.build_overview([]).played is False
    assert module.build_overview([play(GameId.REPAIRMAN, '1', [attempt('a', 1, True)])]).played is True
