from collections import Counter
from dataclasses import dataclass
from enum import StrEnum

from ..metrics import all_attempts, all_problems, first_try_rate, make_chart, percent, stage_result
from ..plays import Attempt, GameId, PlaySession, StageDefinition
from ..report_text import Ability
from ..reports import (
    Chart,
    ChartKind,
    ChartPoint,
    ConfusedPair,
    CornerProgress,
    MartStrip,
    MartStuck,
    StageResult,
    Status
)
from .base import GameModule

MAX_CONFUSED_PAIRS = 3


class MartCorner(StrEnum):
    GROCERY = 'grocery'
    HOUSEHOLD = 'household'
    ELECTRONICS = 'electronics'

    @property
    def title(self) -> str:
        match self:
            case MartCorner.GROCERY:
                return '식료품'
            case MartCorner.HOUSEHOLD:
                return '생활용품'
            case MartCorner.ELECTRONICS:
                return '전자제품'


class BlankRule(StrEnum):
    LAST_SYLLABLE = 'lastSyllable'
    TRICKY_VOWEL = 'trickyVowel'
    LAST_TWO_SYLLABLES = 'lastTwoSyllables'
    ALL = 'all'

    @property
    def erasure_label(self) -> str:
        return '전부 지워짐' if self is BlankRule.ALL else '일부 지워짐'


class MartStep(StrEnum):
    MEANING = 'meaning'
    SOUND = 'sound'
    ASSEMBLE = 'assemble'

    @property
    def label(self) -> str:
        match self:
            case MartStep.MEANING:
                return '뜻'
            case MartStep.SOUND:
                return '소리'
            case MartStep.ASSEMBLE:
                return '조립'

    @property
    def tie_rank(self) -> int:
        match self:
            case MartStep.ASSEMBLE:
                return 0
            case MartStep.SOUND:
                return 1
            case MartStep.MEANING:
                return 2


@dataclass(frozen=True)
class MartRow:
    corner: MartCorner
    tier: int
    blank_rule: BlankRule
    words: list[str]


# Same rows as MART_CORNERS in nua-front/src/data/martWords.ts
ROWS = [
    MartRow(MartCorner.GROCERY, 1, BlankRule.LAST_SYLLABLE, ['우유', '오이', '포도', '두부', '고기', '자두', '가지', '치즈']),
    MartRow(MartCorner.GROCERY, 2, BlankRule.TRICKY_VOWEL, ['사과', '과자', '배추', '새우']),
    MartRow(MartCorner.GROCERY, 3, BlankRule.LAST_TWO_SYLLABLES, ['바나나', '토마토', '고구마', '요거트']),
    MartRow(MartCorner.GROCERY, 4, BlankRule.ALL, ['수박', '당근', '김치', '사탕']),
    MartRow(MartCorner.HOUSEHOLD, 1, BlankRule.LAST_SYLLABLE, ['비누', '휴지', '모자', '바지', '치마']),
    MartRow(MartCorner.HOUSEHOLD, 2, BlankRule.TRICKY_VOWEL, ['세제', '베개', '가위', '의자']),
    MartRow(MartCorner.HOUSEHOLD, 3, BlankRule.LAST_TWO_SYLLABLES, ['수세미', '바구니', '기저귀']),
    MartRow(MartCorner.HOUSEHOLD, 4, BlankRule.ALL, ['칫솔', '치약', '수건', '우산', '양말', '장갑', '거울', '그릇']),
    MartRow(
        MartCorner.ELECTRONICS,
        1,
        BlankRule.LAST_SYLLABLE,
        ['시계', '라디오', '카메라', '마이크', '스피커', '다리미', '마우스', '키보드', '게임기', '드라이기']
    ),
    MartRow(
        MartCorner.ELECTRONICS,
        2,
        BlankRule.ALL,
        ['전구', '밥솥', '이어폰', '리모컨', '노트북', '선풍기', '냉장고', '세탁기', '청소기', '전화기']
    )
]


@dataclass(frozen=True)
class MartDetail:
    step: str
    chosen: str
    expected: str
    slot: int | None = None
    answer_word: str | None = None


def _detail(attempt: Attempt) -> MartDetail:
    return MartDetail(**attempt.detail)


def _step(problem: list[Attempt]) -> MartStep:
    return MartStep(_detail(problem[0]).step)


def _blank_rule(word: str) -> BlankRule:
    for row in ROWS:
        if word in row.words:
            return row.blank_rule

    raise ValueError(f'Unknown mart word {word!r}')


def _cell_status(problems: list[list[Attempt]]) -> Status | None:
    if not problems:
        return None

    worst = max(len(problem) for problem in problems)
    solved = all(problem[-1].correct for problem in problems)

    if worst == 1 and solved:
        return Status.GOOD

    if worst == 2 and solved:
        return Status.CHECK

    return Status.STUCK


class MartModule(GameModule):
    game = GameId.MART
    title = '글자 마트'
    ability = Ability.LANGUAGE
    stages = [
        StageDefinition(word, word, row.corner.value, order)
        for order, (row, word) in enumerate(((row, word) for row in ROWS for word in row.words), start=1)
    ]
    levels = []

    def build_corners(self, by_stage: dict[str, list[PlaySession]]) -> list[CornerProgress]:
        corners: list[CornerProgress] = []

        for corner in MartCorner:
            words = [stage for stage in self.stages if stage.level == corner.value]
            recovered = sum(1 for stage in words if stage_result(by_stage.get(stage.key, [])) is StageResult.CLEARED)
            corners.append(CornerProgress(corner.value, corner.title, recovered, len(words)))

        return corners

    def build_stuck(self, by_stage: dict[str, list[PlaySession]]) -> MartStuck:
        strips: list[MartStrip] = []

        for stage in self.stages:
            sessions = by_stage.get(stage.key)

            if not sessions:
                continue

            problems = all_problems(sessions)
            cells = {step: _cell_status([problem for problem in problems if _step(problem) is step]) for step in MartStep}

            if all(cell in (Status.GOOD, None) for cell in cells.values()):
                continue

            wrong_answers = [
                _detail(attempt).answer_word
                for attempt in all_attempts(sessions)
                if not attempt.correct and _detail(attempt).answer_word
            ]

            strips.append(MartStrip(
                stage.level,
                stage.key,
                cells[MartStep.MEANING],
                cells[MartStep.SOUND],
                cells[MartStep.ASSEMBLE],
                wrong_answers[-1] if wrong_answers else None
            ))

        return MartStuck(strips, self._confused_pairs(by_stage)[:MAX_CONFUSED_PAIRS])

    def _confused_pairs(self, by_stage: dict[str, list[PlaySession]]) -> list[ConfusedPair]:
        counter: Counter[str] = Counter()

        for attempt in all_attempts(session for sessions in by_stage.values() for session in sessions):
            detail = _detail(attempt)

            if detail.step == MartStep.ASSEMBLE and not attempt.correct and detail.chosen != detail.expected:
                counter['↔'.join(sorted([detail.expected, detail.chosen]))] += 1

        return [ConfusedPair(pair, count) for pair, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))]

    def _problems_by_step(self, by_stage: dict[str, list[PlaySession]]) -> dict[MartStep, list[list[Attempt]]]:
        problems = all_problems(session for sessions in by_stage.values() for session in sessions)

        return {step: [problem for problem in problems if _step(problem) is step] for step in MartStep}

    def build_charts(self, by_stage: dict[str, list[PlaySession]]) -> list[Chart]:
        attempts = all_attempts(session for sessions in by_stage.values() for session in sessions)
        assemble_count = sum(1 for attempt in attempts if _detail(attempt).step == MartStep.ASSEMBLE)
        step_points: list[ChartPoint] = []

        for step, problems in self._problems_by_step(by_stage).items():
            rate = first_try_rate(problems)

            if rate is not None:
                step_points.append(ChartPoint(step.label, percent(rate)))

        pair_points = [
            ChartPoint(pair.pair, float(pair.count))
            for pair in self._confused_pairs(by_stage)[:MAX_CONFUSED_PAIRS]
        ]

        erasure_points: list[ChartPoint] = []

        for label in [BlankRule.LAST_SYLLABLE.erasure_label, BlankRule.ALL.erasure_label]:
            problems = [
                problem
                for stage_key, sessions in by_stage.items()
                if _blank_rule(stage_key).erasure_label == label
                for problem in all_problems(sessions)
                if _step(problem) is MartStep.ASSEMBLE
            ]
            rate = first_try_rate(problems)

            if rate is not None:
                erasure_points.append(ChartPoint(label, percent(rate)))

        return [
            make_chart('first_try_by_step', '단계별 첫 시도 정답률', ChartKind.BAR, '%', step_points, len(attempts)),
            make_chart('confused_pairs', '헷갈린 글자 짝', ChartKind.HBAR, '회', pair_points, assemble_count),
            make_chart('assemble_by_erasure', '상품표 지워짐 정도별 정답률', ChartKind.BAR, '%', erasure_points, assemble_count)
        ]

    def find_cause(self, by_stage: dict[str, list[PlaySession]]) -> str | None:
        rates = {
            step: rate
            for step, problems in self._problems_by_step(by_stage).items()
            if (rate := first_try_rate(problems)) is not None
        }

        if not rates:
            return None

        weakest = min(rates, key=lambda step: (rates[step], step.tie_rank))

        match weakest:
            case MartStep.ASSEMBLE:
                pairs = self._confused_pairs(by_stage)

                if pairs:
                    return (
                        f'상품표 글자를 조립할 때 {pairs[0].pair} 글자를 서로 바꿔 넣는 경우가 많았습니다. '
                        '모음·자음 변별(비슷한 글자를 구별하는 힘) 연습이 필요합니다.'
                    )

                return (
                    '상품표 글자를 조립하는 단계에서 다시 시도하는 경우가 많았습니다. '
                    '자모 결합(자음과 모음을 모아 글자를 만드는 힘)을 더 연습하면 좋겠습니다.'
                )
            case MartStep.MEANING:
                return (
                    '상품 그림을 보고 이름을 고르는 문제에서 다시 고르는 경우가 많았습니다. '
                    '어휘 이해(낱말의 뜻을 아는 힘)를 넓혀 주면 좋겠습니다.'
                )
            case MartStep.SOUND:
                return (
                    '들은 소리와 같은 단어를 고르는 문제에서 다시 고르는 경우가 많았습니다. '
                    '음운 인식(말소리를 구별하는 힘)을 더 연습하면 좋겠습니다.'
                )

    def perfect_comment(self) -> str:
        return '한 번에 조립함'

    def struggle_comment(self, problem: list[Attempt]) -> str:
        return f'{_step(problem).label} 단계에서 다시 시도함'
