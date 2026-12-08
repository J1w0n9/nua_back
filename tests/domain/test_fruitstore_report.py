from nua.domain import GameId, games, report_text, reports

from factories import GENERATED_AT, attempt, play

G = GameId.FRUITSTORE


def order(customer: int, no: int, correct: bool, ordered: dict[str, int], delivered: list[tuple[str, int]]) -> object:
    return attempt(
        f'customer-{customer}',
        no,
        correct,
        ordered=ordered,
        delivered_bundles=[{'kind': kind, 'count': count} for kind, count in delivered]
    )


SMALL = {'shell': 2, 'pufferfish': 1, 'clownfish': 1}
MEDIUM = {'shell': 3, 'pufferfish': 2, 'clownfish': 2}
LARGE = {'shell': 4, 'pufferfish': 3, 'clownfish': 3}


def build():
    sessions = [
        play(G, '1', [
            order(1, 1, False, SMALL, [('shell', 3), ('pufferfish', 1), ('clownfish', 1)]),
            order(1, 2, True, SMALL, [('shell', 2), ('pufferfish', 1), ('clownfish', 1)])
        ]),
        play(G, '2', [
            order(1, 1, False, MEDIUM, [('shell', 4), ('pufferfish', 2), ('clownfish', 2)]),
            order(1, 2, False, MEDIUM, [('shell', 6), ('pufferfish', 2), ('clownfish', 2)]),
            order(1, 3, True, MEDIUM, [('shell', 3), ('pufferfish', 2), ('clownfish', 2)])
        ], start_minute=5),
        play(G, '3', [order(1, 1, True, LARGE, [('shell', 4), ('pufferfish', 3), ('clownfish', 3)])], start_minute=10)
    ]

    return games.get_game_module('fruitstore').build_report(sessions, GENERATED_AT)


def test_catalog_has_five_aquarium_stages_on_one_ladder_step():
    module = games.get_game_module('fruitstore')

    assert [stage.key for stage in module.stages] == ['1', '2', '3', '4', '5']
    assert [stage.title for stage in module.stages] == ['1단계', '2단계', '3단계', '4단계', '5단계']
    assert module.title == '꼬마 수족관'
    assert [level.key for level in module.levels] == ['bundle_add']


def test_ladder_and_rows():
    report = build()
    rows = {row.stage_key: row for row in report.stages}

    assert [step.state for step in report.ladder] == [reports.LadderState.CURRENT]
    assert rows['1'].status is reports.Status.CHECK
    assert rows['2'].comment == '1개 더 담았음'
    assert rows['3'].comment == '주문을 한 번에 맞춤'


def test_stuck_lists_wrong_orders_and_error_types():
    stuck = build().stuck

    assert [(item.stage_key, item.ordered_total, item.delivered_total, item.error) for item in stuck.orders] == [
        ('1', 4, 5, 1),
        ('2', 7, 8, 1),
        ('2', 7, 10, 3)
    ]
    assert stuck.orders[0].delivered_bundles == [
        reports.Bundle('shell', 3),
        reports.Bundle('pufferfish', 1),
        reports.Bundle('clownfish', 1)
    ]
    assert stuck.error_types == [
        reports.ErrorTypeCount('count', '한 개 더/덜 (세기)', 2),
        reports.ErrorTypeCount('bundle_combine', '묶음 조합 실패 (더하기)', 1)
    ]


def test_game_charts():
    charts = {chart.key: chart for chart in build().charts}

    assert [(point.label, point.value) for point in charts['first_try_by_type'].points] == [('묶음 더하기', 33.3)]
    assert [(point.label, point.value) for point in charts['error_distribution'].points] == [
        ('-2 이하', 0.0),
        ('-1', 0.0),
        ('정답', 3.0),
        ('+1', 2.0),
        ('+2 이상', 1.0)
    ]


def test_cause_names_the_item_and_direction():
    report = build()

    assert report.cause.startswith('조개 묶음을 담을 때 하나씩 더 넣는 경우가 많았습니다.')
    assert '기수 원리(' in report.cause
    assert report.activities == report_text.Ability.MATH.activities[:2]


def stage_comment(sessions):
    return games.get_game_module('fruitstore').build_report(sessions, GENERATED_AT).stages[0].comment


def test_perfect_clear_then_failed_replay_does_not_crash():
    perfect = play(G, '1', [order(1, 1, True, SMALL, [('shell', 2), ('pufferfish', 1), ('clownfish', 1)])])
    failed = play(
        G,
        '1',
        [order(1, 1, False, SMALL, [('shell', 3), ('pufferfish', 1), ('clownfish', 1)])],
        cleared=False,
        start_minute=5
    )

    assert stage_comment([perfect, failed]) == '1개 더 담았음'


def test_correct_attempt_without_a_wrong_one_gets_a_neutral_comment():
    session = play(G, '1', [order(1, 2, True, SMALL, [('shell', 2), ('pufferfish', 1), ('clownfish', 1)])])

    assert stage_comment([session]) == '다시 시도함'


def test_cleared_stage_without_attempts_has_no_comment():
    assert stage_comment([play(G, '1', [])]) == ''


def aquarium_stage(customers: int) -> list[object]:
    # One session per customer; only the session that serves the third customer clears the stage.
    return [
        play(
            G,
            '1',
            [order(customer, 1, True, SMALL, [('shell', 2), ('pufferfish', 1), ('clownfish', 1)])],
            cleared=customer == 3,
            start_minute=customer
        )
        for customer in range(1, customers + 1)
    ]


def test_stage_is_cleared_only_when_the_third_customer_is_served():
    module = games.get_game_module('fruitstore')

    partial = module.build_report(aquarium_stage(2), GENERATED_AT)
    complete = module.build_report(aquarium_stage(3), GENERATED_AT)

    assert partial.stages[0].result is reports.StageResult.IN_PROGRESS
    assert complete.stages[0].result is reports.StageResult.CLEARED
    assert (complete.summary.progress.cleared, complete.summary.progress.total) == (1, 5)
