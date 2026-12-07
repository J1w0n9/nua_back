from nua.domain import GameId, LevelDefinition, StageDefinition, metrics, reports

from factories import attempt, play

G = GameId.REPAIRMAN


def test_first_try_rate_counts_problems_solved_on_first_attempt():
    session = play(G, '1', [attempt('a', 1, True), attempt('b', 1, False), attempt('b', 2, True)])

    assert metrics.first_try_rate(metrics.problems_of(session)) == 0.5


def test_first_try_rate_is_none_without_problems():
    assert metrics.first_try_rate([]) is None


def test_error_rate_is_wrong_attempts_over_all_attempts():
    assert metrics.error_rate([attempt('a', 1, False), attempt('a', 2, True)]) == 0.5
    assert metrics.error_rate([]) is None


def test_needs_check_at_exact_error_rate_threshold():
    session = play(G, '1', [attempt('a', 1, False), attempt('a', 2, True)])

    assert metrics.needs_check([session]) is True


def test_needs_check_when_one_problem_takes_twice_the_average():
    # 6 attempts / 4 problems = 1.5 average, problem d has 3 = 2 x 1.5, error rate 2/6
    session = play(G, '1', [
        attempt('a', 1, True),
        attempt('b', 1, True),
        attempt('c', 1, True),
        attempt('d', 1, False),
        attempt('d', 2, False),
        attempt('d', 3, True)
    ])

    assert metrics.needs_check([session]) is True


def test_no_check_below_both_thresholds():
    # 5 attempts / 4 problems = 1.25 average, problem d has 2 < 2.5, error rate 1/5
    session = play(G, '1', [
        attempt('a', 1, True),
        attempt('b', 1, True),
        attempt('c', 1, True),
        attempt('d', 1, False),
        attempt('d', 2, True)
    ])

    assert metrics.needs_check([session]) is False


def test_stage_status_rules():
    perfect = play(G, '1', [attempt('a', 1, True)])
    struggled = play(G, '1', [attempt('a', 1, False), attempt('a', 2, True)])
    quit_failing = play(G, '1', [attempt('a', 1, False), attempt('a', 2, False)], cleared=False)
    quit_early = play(G, '1', [attempt('a', 1, True)], cleared=False)

    assert metrics.stage_status([]) is None
    assert metrics.stage_status([perfect]) is reports.Status.GOOD
    assert metrics.stage_status([struggled]) is reports.Status.CHECK
    assert metrics.stage_status([quit_failing]) is reports.Status.STUCK
    assert metrics.stage_status([quit_early]) is reports.Status.CHECK


def test_stage_result_is_cleared_if_any_session_cleared():
    assert metrics.stage_result([]) is reports.StageResult.NOT_STARTED
    assert metrics.stage_result([play(G, '1', [], cleared=False)]) is reports.StageResult.IN_PROGRESS
    assert metrics.stage_result([
        play(G, '1', [], cleared=False),
        play(G, '1', [], cleared=True)
    ]) is reports.StageResult.CLEARED


def test_ladder_marks_first_uncleared_level_current():
    levels = [LevelDefinition('low', '하'), LevelDefinition('mid', '중'), LevelDefinition('high', '상')]
    stages = [
        StageDefinition('1', 'A', 'low', 1),
        StageDefinition('2', 'B', 'mid', 2),
        StageDefinition('3', 'C', 'high', 3)
    ]
    by_stage = {
        '1': [play(G, '1', [], cleared=True)],
        '2': [play(G, '2', [], cleared=False)]
    }

    steps = metrics.build_ladder(levels, stages, by_stage)

    assert [step.state for step in steps] == [
        reports.LadderState.CLEARED,
        reports.LadderState.CURRENT,
        reports.LadderState.NOT_STARTED
    ]


def test_summary_totals_progress_time_and_first_try_rate():
    stages = [StageDefinition('1', 'A', 'low', 1), StageDefinition('2', 'B', 'low', 2)]
    first = play(G, '1', [attempt('a', 1, True)], cleared=True, start_minute=0, seconds=60)
    second = play(G, '2', [attempt('a', 1, False), attempt('a', 2, True)], cleared=False, start_minute=10, seconds=120)

    summary = metrics.build_summary(stages, {'1': [first], '2': [second]})

    assert summary.progress == reports.Progress(1, 2)
    assert summary.total_play_seconds == 180
    assert summary.last_played_at == second.ended_at
    assert summary.first_try_rate == 0.5


def test_make_chart_hides_points_below_minimum_attempts():
    points = [reports.ChartPoint('a', 1.0)]

    hidden = metrics.make_chart('k', 't', reports.ChartKind.BAR, '%', points, 4)
    shown = metrics.make_chart('k', 't', reports.ChartKind.BAR, '%', points, 5)

    assert hidden.insufficient_data is True
    assert hidden.points == []
    assert shown.insufficient_data is False
    assert shown.points == points


def test_first_try_by_stage_chart_marks_bars_below_threshold():
    stages = [StageDefinition('1', 'A', 'low', 1), StageDefinition('2', 'B', 'low', 2)]
    by_stage = {
        '1': [play(G, '1', [attempt('a', 1, True), attempt('b', 1, True), attempt('c', 1, True)])],
        '2': [play(G, '2', [attempt('a', 1, False), attempt('a', 2, True)])]
    }

    chart = metrics.first_try_by_stage_chart(stages, by_stage)

    assert chart.threshold == 50.0
    assert chart.points == [
        reports.ChartPoint('A', 100.0, None),
        reports.ChartPoint('B', 0.0, reports.Status.CHECK)
    ]


def test_trend_chart_needs_three_sessions():
    sessions = [play(G, '1', [attempt('a', 1, minute % 2 == 0)], start_minute=minute) for minute in range(3)]

    assert metrics.trend_chart(sessions[:2]).insufficient_data is True

    chart = metrics.trend_chart(list(reversed(sessions)))

    assert [point.label for point in chart.points] == ['1회', '2회', '3회']
    assert [point.value for point in chart.points] == [100.0, 0.0, 100.0]
