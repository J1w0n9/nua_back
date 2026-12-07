from enum import StrEnum

from .metrics import is_first_try, problems_of
from .plays import PlaySession, StageDefinition

MAX_STRENGTHS = 3


class Ability(StrEnum):
    SHAPE = 'shape'
    CLASSIFY = 'classify'
    LANGUAGE = 'language'
    MATH = 'math'

    @property
    def activities(self) -> list[str]:
        match self:
            case Ability.SHAPE:
                return [
                    '퍼즐을 함께 맞춰 보면 좋습니다.',
                    '블록으로 그림을 보고 똑같이 만들어 보면 좋습니다.',
                    '종이를 접었다 펴서 어떤 모양이 나올지 맞혀 보면 좋습니다.'
                ]
            case Ability.CLASSIFY:
                return [
                    '장난감을 정리하며 물에 뜨는 것과 가라앉는 것을 나눠 보면 좋습니다.',
                    '장을 볼 때 "이걸로 무엇을 할 수 있을까?" 하고 물어보면 좋습니다.'
                ]
            case Ability.LANGUAGE:
                return [
                    '장 보러 가서 상품표에서 배운 글자를 찾아보면 좋습니다.',
                    '손가락으로 등에 글자를 써서 맞혀 보면 좋습니다.'
                ]
            case Ability.MATH:
                return [
                    '간식을 2개씩 묶어 세어 보면 좋습니다.',
                    '동전 놀이로 서로 다른 값을 더해 보면 좋습니다.'
                ]


def pick_activities(ability: Ability, has_cause: bool) -> list[str]:
    return ability.activities[:2] if has_cause else ability.activities[:1]


def object_particle(word: str) -> str:
    last = word[-1] if word else ''

    if '가' <= last <= '힣':
        return '을' if (ord(last) - ord('가')) % 28 else '를'

    return '를'


def build_strengths(stages: list[StageDefinition], by_stage: dict[str, list[PlaySession]]) -> list[str]:
    strengths: list[str] = []

    for stage in stages:
        sessions = sorted(by_stage.get(stage.key, []), key=lambda session: session.started_at)

        if not sessions:
            continue

        particle = object_particle(stage.title)
        first_problems = problems_of(sessions[0])

        if first_problems and all(is_first_try(problem) for problem in first_problems):
            strengths.append(f'{stage.title}{particle} 처음부터 한 번에 해냈습니다.')

        cleared = [session for session in sessions if session.cleared]

        if len(cleared) >= 2:
            faster = int(cleared[0].duration_seconds - cleared[-1].duration_seconds)

            if faster > 0:
                strengths.append(f'{stage.title}{particle} 처음보다 {faster}초 빨리 마쳤습니다.')

    played = sum(1 for stage in stages if by_stage.get(stage.key))

    if not strengths and played:
        return [f'꾸준히 {played}개 스테이지에 도전했습니다.']

    return strengths[:MAX_STRENGTHS]
