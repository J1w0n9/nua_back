import pytest

from nua.domain import GameId, InvalidPlayException, games, report_text, reports

from factories import GENERATED_AT, attempt, play

G = GameId.DAISO
STAGE = 'squirrel_flower'


def build():
    sessions = [
        play(G, STAGE, [attempt('request', 1, False, item='sock')], cleared=False),
        play(G, STAGE, [attempt('request', 1, False, item='sock'), attempt('request', 2, True, item='bucket')], start_minute=5)
    ]

    return games.get_game_module('daiso').build_report(sessions, GENERATED_AT)


def test_unknown_item_is_rejected():
    with pytest.raises(InvalidPlayException):
        games.get_game_module('daiso').validate_play(play(G, STAGE, [attempt('request', 1, False, item='hat')]))


def test_stage_row():
    row = build().stages[0]

    assert row.result is reports.StageResult.CLEARED
    assert row.status is reports.Status.CHECK
    assert row.comment == '양말을 먼저 골랐음'


def test_stuck_counts_missed_properties_and_items():
    stuck = build().stuck

    assert stuck.missed_properties == [reports.PropertyCount('물이 샌다', 2)]
    assert stuck.wrong_items == [reports.WrongItem(STAGE, '양말', 2)]


def test_charts_wait_for_more_records():
    charts = {chart.key: chart for chart in build().charts}

    assert charts['wrong_by_property'].insufficient_data is True
    assert charts['picks_by_stage'].insufficient_data is True


def test_cause_and_activities():
    report = build()

    assert report.cause.startswith("'물이 샌다'는 점을 놓치고 양말을 고른 경우가 있었습니다.")
    assert report.activities == report_text.Ability.CLASSIFY.activities[:2]


def stage_comment(sessions):
    return games.get_game_module('daiso').build_report(sessions, GENERATED_AT).stages[0].comment


def test_perfect_clear_then_failed_replay_does_not_crash():
    perfect = play(G, STAGE, [attempt('request', 1, True, item='bucket')])
    failed = play(G, STAGE, [attempt('request', 1, False, item='sock')], cleared=False, start_minute=5)

    assert stage_comment([perfect, failed]) == '양말을 먼저 골랐음'


def test_correct_attempt_without_a_wrong_one_gets_a_neutral_comment():
    session = play(G, STAGE, [attempt('request', 2, True, item='bucket')])

    assert stage_comment([session]) == '다시 시도함'


def test_cleared_stage_without_attempts_has_no_comment():
    assert stage_comment([play(G, STAGE, [])]) == ''
