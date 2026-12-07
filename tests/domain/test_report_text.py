from nua.domain import GameId, StageDefinition, report_text

from factories import attempt, play

G = GameId.REPAIRMAN
STAGES = [StageDefinition('1', '진주 조개', 'low', 1), StageDefinition('2', '수박', 'low', 2)]


def test_object_particle_follows_final_consonant():
    assert report_text.object_particle('조개') == '를'
    assert report_text.object_particle('수박') == '을'
    assert report_text.object_particle('ㅗ') == '를'


def test_strength_for_stage_solved_perfectly_in_first_session():
    by_stage = {'1': [play(G, '1', [attempt('a', 1, True), attempt('b', 1, True)])]}

    assert report_text.build_strengths(STAGES, by_stage) == ['진주 조개를 처음부터 한 번에 해냈습니다.']


def test_strength_for_stage_cleared_faster_than_before():
    by_stage = {'2': [
        play(G, '2', [attempt('a', 1, False), attempt('a', 2, True)], start_minute=0, seconds=120),
        play(G, '2', [attempt('a', 1, False), attempt('a', 2, True)], start_minute=10, seconds=90)
    ]}

    assert report_text.build_strengths(STAGES, by_stage) == ['수박을 처음보다 30초 빨리 마쳤습니다.']


def test_strength_falls_back_to_effort():
    by_stage = {'1': [play(G, '1', [attempt('a', 1, False), attempt('a', 2, True)])]}

    assert report_text.build_strengths(STAGES, by_stage) == ['꾸준히 1개 스테이지에 도전했습니다.']


def test_no_strengths_without_records():
    assert report_text.build_strengths(STAGES, {}) == []


def test_pick_activities_gives_two_with_cause_and_one_without():
    activities = report_text.Ability.MATH.activities

    assert report_text.pick_activities(report_text.Ability.MATH, True) == activities[:2]
    assert report_text.pick_activities(report_text.Ability.MATH, False) == activities[:1]
