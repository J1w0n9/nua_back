from collections import Counter
from dataclasses import dataclass

from ..metrics import all_attempts, all_problems, average_attempts, make_chart
from ..plays import Attempt, GameId, InvalidPlayException, LevelDefinition, PlaySession, StageDefinition
from ..report_text import Ability, object_particle
from ..reports import Chart, ChartKind, ChartPoint, DaisoStuck, PropertyCount, WrongItem
from .base import GameModule

BASIC = LevelDefinition('basic', '기본')


@dataclass(frozen=True)
class DaisoItem:
    key: str
    name: str
    correct: bool
    missed_property: str | None = None


@dataclass(frozen=True)
class DaisoStage:
    key: str
    title: str
    items: list[DaisoItem]


# Same choices as nua-front/src/games/daiso/game.ts
DAISO_STAGES = [
    DaisoStage(
        'squirrel_flower',
        '시든 꽃 다람쥐',
        [DaisoItem('bucket', '양동이', True), DaisoItem('sock', '양말', False, '물이 샌다')]
    )
]


def _find_item(item_key: str) -> DaisoItem | None:
    for stage in DAISO_STAGES:
        for item in stage.items:
            if item.key == item_key:
                return item

    return None


def _item(attempt: Attempt) -> DaisoItem:
    item = _find_item(attempt.detail['item'])

    if item is None:
        raise InvalidPlayException(f'Unknown item {attempt.detail["item"]!r}')

    return item


class DaisoModule(GameModule):
    game = GameId.DAISO
    title = '만물상'
    ability = Ability.CLASSIFY
    stages = [StageDefinition(stage.key, stage.title, BASIC.key, order) for order, stage in enumerate(DAISO_STAGES, start=1)]
    levels = [BASIC]

    def validate_play(self, session: PlaySession):
        super().validate_play(session)
        stage = next(stage for stage in DAISO_STAGES if stage.key == session.stage_key)
        keys = {item.key for item in stage.items}

        for attempt in session.attempts:
            if attempt.detail.get('item') not in keys:
                raise InvalidPlayException(f'Unknown item {attempt.detail.get("item")!r} for stage {stage.key!r}')

    def _wrong(self, by_stage: dict[str, list[PlaySession]]) -> list[tuple[str, DaisoItem]]:
        return [
            (stage_key, _item(attempt))
            for stage_key, sessions in by_stage.items()
            for attempt in all_attempts(sessions)
            if not attempt.correct
        ]

    def build_stuck(self, by_stage: dict[str, list[PlaySession]]) -> DaisoStuck:
        wrong = self._wrong(by_stage)
        properties = Counter(item.missed_property for _, item in wrong if item.missed_property)
        items = Counter((stage_key, item.name) for stage_key, item in wrong)

        return DaisoStuck(
            [PropertyCount(name, count) for name, count in properties.most_common()],
            [WrongItem(stage_key, name, count) for (stage_key, name), count in items.most_common()]
        )

    def build_charts(self, by_stage: dict[str, list[PlaySession]]) -> list[Chart]:
        attempt_count = len(all_attempts(session for group in by_stage.values() for session in group))
        stuck = self.build_stuck(by_stage)
        property_points = [ChartPoint(entry.property, float(entry.count)) for entry in stuck.missed_properties]
        pick_points = [
            ChartPoint(stage.title, round(average_attempts(all_problems(by_stage[stage.key])), 1))
            for stage in self.stages
            if stage.key in by_stage
        ]

        return [
            make_chart('wrong_by_property', '놓친 속성별 오답 횟수', ChartKind.HBAR, '회', property_points, attempt_count),
            make_chart('picks_by_stage', '스테이지별 정답까지 고른 횟수', ChartKind.BAR, '회', pick_points, attempt_count)
        ]

    def find_cause(self, by_stage: dict[str, list[PlaySession]]) -> str | None:
        missed = Counter((item.missed_property, item.name) for _, item in self._wrong(by_stage) if item.missed_property)

        if not missed:
            return None

        (missed_property, name), _ = missed.most_common(1)[0]

        return (
            f"'{missed_property}'는 점을 놓치고 {name}{object_particle(name)} 고른 경우가 있었습니다. "
            '물건을 썼을 때의 결과를 떠올리는 인과 추론(원인과 결과를 이어 생각하는 힘)을 연습하면 좋겠습니다.'
        )

    def perfect_comment(self) -> str:
        return '바로 맞는 물건을 고름'

    def struggle_comment(self, problem: list[Attempt]) -> str:
        wrong = next((attempt for attempt in problem if not attempt.correct), None)

        if wrong is None:
            return '다시 시도함'

        name = _item(wrong).name

        return f'{name}{object_particle(name)} 먼저 골랐음'
