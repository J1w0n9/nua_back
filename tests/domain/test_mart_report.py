from nua.domain import GameId, games, report_text, reports

from factories import GENERATED_AT, attempt, play

G = GameId.MART


def meaning(no: int, correct: bool, word: str) -> object:
    return attempt('meaning', no, correct, step='meaning', chosen=word if correct else '오이', expected=word)


def sound(no: int, correct: bool, word: str) -> object:
    return attempt('sound', no, correct, step='sound', chosen=word if correct else '오이', expected=word)


def assemble(slot: int, no: int, correct: bool, expected: str, chosen: str, answer_word: str | None = None) -> object:
    return attempt(
        f'assemble:{slot}',
        no,
        correct,
        step='assemble',
        chosen=chosen,
        expected=expected,
        slot=slot,
        answer_word=answer_word
    )


def build():
    sessions = [
        play(G, '우유', [meaning(1, True, '우유'), sound(1, True, '우유'), assemble(1, 1, True, 'ㅠ', 'ㅠ')]),
        play(G, '두부', [
            meaning(1, True, '두부'),
            sound(1, True, '두부'),
            assemble(1, 1, False, 'ㅜ', 'ㅗ', '두보'),
            assemble(1, 2, False, 'ㅜ', 'ㅗ', '두보'),
            assemble(1, 3, False, 'ㅜ', 'ㅗ', '두보'),
            assemble(1, 4, True, 'ㅜ', 'ㅜ')
        ], start_minute=5),
        play(G, '수박', [
            meaning(1, False, '수박'),
            meaning(2, True, '수박'),
            sound(1, True, '수박'),
            assemble(0, 1, True, 'ㅅ', 'ㅅ')
        ], start_minute=10)
    ]

    return games.get_game_module('mart').build_report(sessions, GENERATED_AT)


def test_catalog_has_sixty_words_in_three_corners():
    module = games.get_game_module('mart')

    assert len(module.stages) == 60
    assert module.levels == []
    assert module.find_stage('수박').level == 'grocery'
    assert module.find_stage('드라이기').level == 'electronics'


def test_corners_count_recovered_labels_and_no_ladder():
    report = build()

    assert report.ladder is None
    assert report.corners == [
        reports.CornerProgress('grocery', '식료품', 3, 20),
        reports.CornerProgress('household', '생활용품', 0, 20),
        reports.CornerProgress('electronics', '전자제품', 0, 20)
    ]


def test_strips_only_show_words_with_trouble():
    strips = {strip.word: strip for strip in build().stuck.strips}

    assert set(strips) == {'두부', '수박'}
    assert strips['두부'] == reports.MartStrip('grocery', '두부', reports.Status.GOOD, reports.Status.GOOD, reports.Status.STUCK, '두보')
    assert strips['수박'].meaning is reports.Status.CHECK
    assert strips['수박'].wrong_answer is None


def test_confused_pairs_are_unordered_and_counted():
    assert build().stuck.confused_pairs == [reports.ConfusedPair('ㅗ↔ㅜ', 3)]


def test_game_charts():
    charts = {chart.key: chart for chart in build().charts}

    assert [(point.label, point.value) for point in charts['first_try_by_step'].points] == [
        ('뜻', 66.7),
        ('소리', 100.0),
        ('조립', 66.7)
    ]
    assert [(point.label, point.value) for point in charts['confused_pairs'].points] == [('ㅗ↔ㅜ', 3.0)]
    assert [(point.label, point.value) for point in charts['assemble_by_erasure'].points] == [
        ('일부 지워짐', 50.0),
        ('전부 지워짐', 100.0)
    ]


def test_comments_cause_and_activities():
    report = build()
    rows = {row.stage_key: row for row in report.stages}

    assert rows['우유'].comment == '한 번에 조립함'
    assert rows['두부'].comment == '조립 단계에서 다시 시도함'
    assert report.cause.startswith('상품표 글자를 조립할 때 ㅗ↔ㅜ 글자를 서로 바꿔 넣는 경우가 많았습니다.')
    assert report.activities == report_text.Ability.LANGUAGE.activities[:2]


def test_tie_prefers_the_struggled_step_over_a_first_try_step():
    session = play(G, '우유', [meaning(1, True, '우유'), sound(2, True, '우유')])
    report = games.get_game_module('mart').build_report([session], GENERATED_AT)

    assert report.stages[0].comment == '소리 단계에서 다시 시도함'


def test_cleared_stage_without_attempts_has_no_comment():
    report = games.get_game_module('mart').build_report([play(G, '우유', [])], GENERATED_AT)

    assert report.stages[0].comment == ''
