from nua.domain import GameId

from factories import attempt, play


def test_duration_seconds_is_end_minus_start():
    session = play(GameId.REPAIRMAN, '1', [attempt('a', 1, True)], seconds=95)

    assert session.duration_seconds == 95


def test_game_id_values_match_frontend_ids():
    assert [game.value for game in GameId] == ['repairman', 'mart', 'fruitstore', 'daiso']
