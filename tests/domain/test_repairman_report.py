from nua.domain import GameId, games, report_text, reports

from factories import GENERATED_AT, attempt, play

G = GameId.REPAIRMAN


def piece(key: str, no: int, correct: bool, label: str) -> object:
    return attempt(key, no, correct, piece_label=label, hold_ms=2000, rotations=1, flips=0)


def build():
    sessions = [
        play(G, '1', [piece('wheel', 1, True, '바퀴'), piece('body', 1, True, '몸통')], seconds=60),
        play(G, '11', [
            piece('wing', 1, False, '날개'),
            piece('wing', 2, False, '날개'),
            piece('wing', 3, False, '날개'),
            piece('wing', 4, True, '날개'),
            piece('tail', 1, True, '꼬리')
        ], start_minute=5, seconds=180)
    ]

    return games.get_game_module('repairman').build_report(sessions, GENERATED_AT)


def test_catalog_has_seventeen_stages_in_three_levels():
    module = games.get_game_module('repairman')

    assert len(module.stages) == 17
    assert [level.key for level in module.levels] == ['low', 'mid', 'high']
    assert module.find_stage('4').level == 'low'
    assert module.find_stage('5').level == 'mid'
    assert module.find_stage('11').level == 'high'


def test_stage_rows_have_status_and_comment():
    rows = {row.stage_key: row for row in build().stages}

    assert rows['1'].status is reports.Status.GOOD
    assert rows['1'].comment == '모든 조각을 한 번에 맞힘'
    assert rows['11'].status is reports.Status.CHECK
    assert rows['11'].comment == '날개 조각에서 오래 걸림'
    assert rows['11'].attempts == 5
    assert rows['11'].duration_seconds == 180


def test_ladder_shows_low_level_in_progress():
    assert [step.state for step in build().ladder] == [
        reports.LadderState.CURRENT,
        reports.LadderState.NOT_STARTED,
        reports.LadderState.NOT_STARTED
    ]


def test_heatmap_only_covers_troubled_stages():
    pieces = build().stuck.pieces

    assert {piece.stage_key for piece in pieces} == {'11'}
    wing = next(piece for piece in pieces if piece.piece_key == 'wing')
    assert wing.piece_label == '날개'
    assert wing.attempts == 4
    assert wing.hold_seconds == 8.0
    assert wing.rotations == 4
    assert wing.status is reports.Status.CHECK
    tail = next(piece for piece in pieces if piece.piece_key == 'tail')
    assert tail.status is reports.Status.GOOD


def test_game_charts():
    charts = {chart.key: chart for chart in build().charts}

    assert [(point.label, point.value) for point in charts['attempts_by_piece_type'].points] == [
        ('연결부 조각', 1.0),
        ('회전 조각', 2.5)
    ]
    assert [(point.label, point.value) for point in charts['time_by_level'].points] == [
        ('하', 1.0),
        ('상', 3.0)
    ]
    assert charts['first_try_by_stage'].insufficient_data is False
    assert charts['trend'].insufficient_data is True


def test_cause_and_activities_point_to_mental_rotation():
    report = build()

    assert report.cause.startswith('회전이 필요한 날개 조각에서 시간이 길어졌습니다.')
    assert '심적 회전(' in report.cause
    assert report.activities == report_text.Ability.SHAPE.activities[:2]
    assert report.strengths == ['진주 조개를 처음부터 한 번에 해냈습니다.']
