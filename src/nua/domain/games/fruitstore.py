from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from ..metrics import all_attempts, all_problems, first_try_rate, make_chart, percent
from ..plays import Attempt, GameId, LevelDefinition, PlaySession, StageDefinition
from ..report_text import Ability
from ..reports import Bundle, Chart, ChartKind, ChartPoint, ErrorTypeCount, FruitstoreOrder, FruitstoreStuck
from .base import GameModule

BUNDLE_ADD = LevelDefinition('bundle_add', '묶음 더하기')
ERROR_BUCKETS = ['-2 이하', '-1', '정답', '+1', '+2 이상']


class ItemKind(StrEnum):
    SHELL = 'shell'
    PUFFERFISH = 'pufferfish'
    CLOWNFISH = 'clownfish'
    FISH = 'fish'
    SEAWEED = 'seaweed'

    @property
    def label(self) -> str:
        match self:
            case ItemKind.SHELL:
                return '조개'
            case ItemKind.PUFFERFISH:
                return '복어'
            case ItemKind.CLOWNFISH:
                return '니모'
            case ItemKind.FISH:
                return '물고기'
            case ItemKind.SEAWEED:
                return '해초'


class OrderErrorType(StrEnum):
    COUNT = 'count'
    BUNDLE_COMBINE = 'bundle_combine'

    @property
    def label(self) -> str:
        match self:
            case OrderErrorType.COUNT:
                return '한 개 더/덜 (세기)'
            case OrderErrorType.BUNDLE_COMBINE:
                return '묶음 조합 실패 (더하기)'


@dataclass(frozen=True)
class FruitstoreDetail:
    ordered: dict[str, int]
    delivered_bundles: list[Bundle] = field(default_factory=list)

    @property
    def ordered_total(self) -> int:
        return sum(self.ordered.values())

    @property
    def delivered_total(self) -> int:
        return sum(bundle.count for bundle in self.delivered_bundles)

    @property
    def error(self) -> int:
        return self.delivered_total - self.ordered_total

    def kind_differences(self) -> dict[str, int]:
        delivered: Counter[str] = Counter()

        for bundle in self.delivered_bundles:
            delivered[bundle.kind] += bundle.count

        kinds = set(self.ordered) | set(delivered)

        return {kind: delivered[kind] - self.ordered.get(kind, 0) for kind in kinds}


def _detail(attempt: Attempt) -> FruitstoreDetail:
    raw: dict[str, Any] = attempt.detail

    return FruitstoreDetail(
        dict(raw['ordered']),
        [Bundle(bundle['kind'], bundle['count']) for bundle in raw['delivered_bundles']]
    )


def _error_type(attempt: Attempt) -> OrderErrorType | None:
    if attempt.correct:
        return None

    return OrderErrorType.COUNT if abs(_detail(attempt).error) == 1 else OrderErrorType.BUNDLE_COMBINE


def _error_bucket(attempt: Attempt) -> str | None:
    if attempt.correct:
        return '정답'

    error = _detail(attempt).error

    if error == 0:
        return None

    if error <= -2:
        return '-2 이하'

    if error >= 2:
        return '+2 이상'

    return f'{error:+d}'


class FruitstoreModule(GameModule):
    game = GameId.FRUITSTORE
    title = '꼬마 수족관'
    ability = Ability.MATH
    stages = [StageDefinition(str(order), f'{order}단계', BUNDLE_ADD.key, order) for order in range(1, 6)]
    levels = [BUNDLE_ADD]

    def build_stuck(self, by_stage: dict[str, list[PlaySession]]) -> FruitstoreStuck:
        orders: list[FruitstoreOrder] = []
        counter: Counter[OrderErrorType] = Counter()

        for stage in self.stages:
            for attempt in all_attempts(by_stage.get(stage.key, [])):
                error_type = _error_type(attempt)

                if error_type is None:
                    continue

                detail = _detail(attempt)
                counter[error_type] += 1
                orders.append(FruitstoreOrder(
                    stage.key,
                    detail.ordered_total,
                    detail.delivered_bundles,
                    detail.delivered_total,
                    detail.error
                ))

        error_types = [
            ErrorTypeCount(error_type.value, error_type.label, counter[error_type])
            for error_type in OrderErrorType
            if counter[error_type]
        ]

        return FruitstoreStuck(orders, error_types)

    def build_charts(self, by_stage: dict[str, list[PlaySession]]) -> list[Chart]:
        sessions = [session for group in by_stage.values() for session in group]
        attempts = all_attempts(sessions)
        rate = first_try_rate(all_problems(sessions))
        type_points = [] if rate is None else [ChartPoint(BUNDLE_ADD.title, percent(rate))]
        buckets: Counter[str] = Counter()

        for attempt in attempts:
            bucket = _error_bucket(attempt)

            if bucket is not None:
                buckets[bucket] += 1

        distribution_points = [ChartPoint(label, float(buckets[label])) for label in ERROR_BUCKETS]

        return [
            make_chart('first_try_by_type', '문제 유형별 정답률', ChartKind.BAR, '%', type_points, len(attempts)),
            make_chart('error_distribution', '수량 오차 분포', ChartKind.BAR, '회', distribution_points, len(attempts))
        ]

    def find_cause(self, by_stage: dict[str, list[PlaySession]]) -> str | None:
        attempts = all_attempts(session for group in by_stage.values() for session in group)
        counter = Counter(error_type for attempt in attempts if (error_type := _error_type(attempt)) is not None)

        if not counter:
            return None

        weakest = max(OrderErrorType, key=lambda error_type: counter[error_type])

        if weakest is OrderErrorType.BUNDLE_COMBINE:
            return (
                '주문 수량에 맞게 묶음을 조합하는 데서 다시 담는 경우가 많았습니다. '
                '수의 분해와 합성(수를 나누고 모으는 힘)을 더 연습하면 좋겠습니다.'
            )

        kinds: Counter[str] = Counter()
        net = 0

        for attempt in attempts:
            if _error_type(attempt) is not OrderErrorType.COUNT:
                continue

            detail = _detail(attempt)
            net += detail.error

            for kind, difference in detail.kind_differences().items():
                if difference:
                    kinds[kind] += 1

        item = ItemKind(kinds.most_common(1)[0][0]).label
        direction = '더' if net > 0 else '덜'

        return (
            f'{item} 묶음을 담을 때 하나씩 {direction} 넣는 경우가 많았습니다. '
            '기수 원리(마지막에 센 수가 전체 개수라는 원리)를 연습하면 좋겠습니다.'
        )

    def perfect_comment(self) -> str:
        return '주문을 한 번에 맞춤'

    def struggle_comment(self, problem: list[Attempt]) -> str:
        wrong = next((attempt for attempt in problem if not attempt.correct), None)

        if wrong is None:
            return '다시 시도함'

        error = _detail(wrong).error

        if error > 0:
            return f'{error}개 더 담았음'

        if error < 0:
            return f'{-error}개 덜 담았음'

        return '다른 종류를 담았음'
